"""Optional independent CPU shadow worker; no exposed unvalidated forecasts."""
from datetime import timedelta
from time import sleep
import os
from math import isfinite
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import close_old_connections
from backend.models import OptionsSnapshot, OptionsKalmanForecast
from backend.decision_store import latest_snapshots
from backend.options_volatility import continuous_observations
from backend.options_forecasts import ZONE

VERSION="kronos_mini_calendar_v1"

def target_dates(today):
    result=[]
    day=today
    while len(result)<5:
        day+=timedelta(days=1)
        if day.weekday() not in (3,4):
            result.append(day)
    return result

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--loop",action="store_true")
    def handle(self,*args,**options):
        import pandas as pd
        import torch
        from model import Kronos,KronosTokenizer,KronosPredictor
        device=os.environ.get("KRONOS_DEVICE","cpu")
        if device!="cpu" and not torch.cuda.is_available():
            raise CommandError("CUDA unavailable in this image; use CPU or a CUDA-enabled custom image")
        self.stdout.write(f"Kronos device={device}; torch={torch.__version__}; CUDA={torch.version.cuda}")
        if device.startswith("cuda"):
            self.stdout.write(f"GPU: {torch.cuda.get_device_name(device)}")
        tokenizer=KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-2k")
        model=Kronos.from_pretrained("NeoQuasar/Kronos-mini")
        predictor=KronosPredictor(model,tokenizer,device=device,max_context=512)
        self.stdout.write("Kronos model loaded")
        while True:
            close_old_connections()
            try:
                self.cycle(predictor,pd,torch)
            except Exception as exc:
                self.stderr.write(f"Kronos cycle failed: {type(exc).__name__}: {exc}")
                if not options["loop"]:
                    raise
            finally:
                close_old_connections()
            if not options["loop"]: return
            sleep(900)
    def cycle(self,predictor,pd,torch):
        now=timezone.now()
        today=now.astimezone(ZONE).date()
        record=OptionsSnapshot.objects.first()
        if not record or now-record.retrieved_at>timedelta(minutes=15):
            return
        codes={r["underlying_code"] for r in record.rows}
        snapshots=latest_snapshots(list(codes),now)
        for code,snap in snapshots.items():
            observations=continuous_observations(snap.bars,today)
            if not observations: continue
            # Explicit target dates are preserved in outcome_session until evaluation.
            for row in OptionsKalmanForecast.objects.filter(ins_code=code,version=VERSION,state="PENDING",created_at__lt=snap.retrieved_at):
                target=row.outcome_session
                if target is None or observations[-1][0]<target: continue
                origin=next((x for x in observations if x[0]==row.origin_session),None)
                outcome=next((x for x in observations if x[0]==target),None)
                if origin is None or float(origin[1])!=row.origin_close or outcome is None:
                    row.state="REJECTED";row.reason="TARGET_OR_ORIGIN_UNVERIFIED"
                else:
                    row.state="EVALUATED";row.actual_close=float(outcome[1])
                row.evaluated_at=timezone.now();row.outcome_snapshot=snap
                row.save(update_fields=["state","reason","actual_close","evaluated_at","outcome_snapshot"])
            if len(observations)<61 or snap.retrieved_at.astimezone(ZONE).date()!=today: continue
            origin,close,_=observations[-1]
            if not 1<=(today-origin).days<=4: continue
            if OptionsKalmanForecast.objects.filter(ins_code=code,version=VERSION,origin_session=origin).exists(): continue
            bars=snap.bars[-len(observations):]
            frame=pd.DataFrame([{k:float(b[k]) for k in ("open","high","low","close","volume")} for b in bars])
            if not all(isfinite(x) for x in frame.to_numpy().flatten()): continue
            dates=target_dates(today)
            torch.manual_seed(42)
            with torch.inference_mode():
                predicted=predictor.predict(df=frame,x_timestamp=pd.Series(pd.to_datetime([b["session_date"] for b in bars])),
                    y_timestamp=pd.Series(pd.to_datetime(dates)),pred_len=5,T=1.0,top_p=.9,sample_count=4,verbose=False)
            values=list(predicted["close"])
            if len(values)!=5 or not all(isfinite(x) and x>0 for x in values): continue
            from django.db import transaction
            with transaction.atomic():
                for h,(target,value) in enumerate(zip(dates,values),1):
                    OptionsKalmanForecast.objects.get_or_create(ins_code=code,version=VERSION,origin_session=origin,horizon=h,
                        defaults={"created_at":timezone.now(),"origin_snapshot":snap,"origin_close":float(close),"predicted_close":float(value),"outcome_session":target})
            self.stdout.write(f"{code}: stored 5 Kronos shadow records")
