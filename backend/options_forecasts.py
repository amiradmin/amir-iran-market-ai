"""Prospective shadow forecasts; never publish unvalidated future prices."""
from datetime import date, timedelta
from decimal import Decimal
from math import isfinite
from zoneinfo import ZoneInfo
from django.db import transaction
from django.utils import timezone
from backend.models import OptionsKalmanForecast
from backend.options_kalman import describe_kalman
from backend.options_volatility import continuous_observations

VERSION="kalman_shadow_v1"
ZONE=ZoneInfo("Asia/Tehran")

def resolve(origin_day, origin_close, horizon, created_day, observations):
    # Reject known already-started targets: session dates must be strictly after recording day.
    later=[item for item in observations if item[0]>origin_day]
    if not later:
        return "PENDING",None,""
    if later[0][0]<=created_day:
        return "REJECTED",None,"TARGET_NOT_STRICTLY_AFTER_RECORDING_DAY"
    if later[0][2]!=Decimal(str(origin_close)):
        return "REJECTED",None,"REFERENCE_CHAIN_BREAK"
    if len(later)<horizon:
        return "PENDING",None,""
    return "EVALUATED",later[horizon-1],""

@transaction.atomic
def process_snapshot(snapshot):
    now=timezone.now()
    today=now.astimezone(ZONE).date()
    if snapshot.retrieved_at>now:
        return
    observations=continuous_observations(snapshot.bars,today)
    if not observations:
        return
    last_day,last_close,_=observations[-1]
    pending=OptionsKalmanForecast.objects.select_for_update().filter(ins_code=snapshot.ins_code,version=VERSION,state="PENDING",created_at__lt=snapshot.retrieved_at)
    for record in pending:
        origin=next((x for x in observations if x[0]==record.origin_session),None)
        if origin is None:
            if last_day>record.origin_session:
                record.state="REJECTED";record.reason="ORIGIN_NOT_IN_CONTINUOUS_SUFFIX"
            else:
                continue
        elif origin[1]!=Decimal(str(record.origin_close)):
            record.state="REJECTED";record.reason="ORIGIN_REVISED"
        else:
            record.state,target,record.reason=resolve(record.origin_session,record.origin_close,record.horizon,record.created_at.astimezone(ZONE).date(),observations)
            if target:
                record.outcome_session=target[0];record.actual_close=float(target[1])
        if record.state!="PENDING":
            record.evaluated_at=now;record.outcome_snapshot=snapshot
            record.save(update_fields=["state","reason","outcome_session","actual_close","evaluated_at","outcome_snapshot"])
    # Only recent origins. Forecast target must be strictly after the creation date.
    # Since daily source excludes same-day bars, an intervening traded day may invalidate the origin.
    # This conservative gate is explicit, rather than silently treating that day as future.
    if snapshot.retrieved_at.astimezone(ZONE).date()!=today or not 1 <= (today-last_day).days <= 4:
        return
    finding=describe_kalman(snapshot.bars,today,shadow=True)
    for h,estimate in finding.get("shadow_estimates",{}).items():
        if isfinite(estimate) and estimate>0:
            OptionsKalmanForecast.objects.get_or_create(ins_code=snapshot.ins_code,version=VERSION,origin_session=last_day,horizon=h,
                defaults={"created_at":now,"origin_snapshot":snapshot,"origin_close":float(last_close),"predicted_close":estimate})

def summary(code, version=VERSION):
    records=list(OptionsKalmanForecast.objects.filter(ins_code=code,version=version).order_by("-origin_session","horizon")[:2500])
    rows=[]
    for h in range(1,6):
        group=[r for r in records if r.horizon==h]
        evaluated=[r for r in group if r.state=="EVALUATED" and r.actual_close is not None]
        directional=[r for r in evaluated if r.actual_close!=r.origin_close]
        n=len(evaluated)
        rows.append({"horizon":h,"pending":sum(r.state=="PENDING" for r in group),"rejected":sum(r.state=="REJECTED" for r in group),"evaluated":n,
                     "mae_fraction":sum(abs(r.predicted_close-r.actual_close)/r.origin_close for r in evaluated)/n if n else None,
                     "baseline_mae_fraction":sum(abs(r.origin_close-r.actual_close)/r.origin_close for r in evaluated)/n if n else None,
                     "direction_samples":len(directional),
                     "direction_accuracy":sum((r.predicted_close-r.origin_close)*(r.actual_close-r.origin_close)>0 for r in directional)/len(directional) if directional else None})
    return {"status":"SHADOW_RESEARCH","decision":"NOT_READY","forecast_status":"NOT_READY","version":version,
            "calendar_status":"UNVERIFIED","horizon_unit":"observed_traded_bars","horizons":rows}
