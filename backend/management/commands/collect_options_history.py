"""Collect completed daily histories for the dynamic options universe."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from time import sleep
from zoneinfo import ZoneInfo
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections
from backend.models import OptionsSnapshot, DailyHistorySnapshot
from backend.decision_store import latest_snapshots
from backend.tsetmc import fetch_history
from backend.options_forecasts import process_snapshot

class Command(BaseCommand):
    help="Collect daily history for discovered options underlyings."

    def add_arguments(self, parser):
        parser.add_argument("--loop",action="store_true")
        parser.add_argument("--force",action="store_true")
        parser.add_argument("--interval",type=int,default=900)

    def handle(self,*args,**options):
        interval=options["interval"]
        if not 300<=interval<=86400:
            raise CommandError("interval must be 300–86400 seconds")
        while True:
            close_old_connections()
            try:
                self.collect(options["force"])
            except (DatabaseError,CommandError) as exc:
                self.stderr.write(str(exc))
                if not options["loop"]:
                    raise CommandError(str(exc)) from exc
            finally:
                close_old_connections()
            if not options["loop"]:
                return
            sleep(interval)

    def collect(self,force):
        now=datetime.now(timezone.utc)
        record=OptionsSnapshot.objects.first()
        if not record or now-record.retrieved_at>timedelta(minutes=15):
            raise CommandError("No recent options universe; retry after collector succeeds")
        universe={r["underlying_code"]:r["underlying"] for r in record.rows}
        existing=latest_snapshots(list(universe),now)
        # One history retrieval per Tehran calendar day after success; failed requests retry on next cycle.
        today=now.astimezone(ZoneInfo("Asia/Tehran")).date()
        zone=ZoneInfo("Asia/Tehran")
        pending=[c for c in sorted(universe) if force or c not in existing or existing[c].retrieved_at.astimezone(zone).date()!=today]
        def fetch(c):
            for attempt in range(3):
                result = fetch_history({"ins_code":c,"volume_unit":"native_quantity"},today)
                if result is not None:
                    return result
                if attempt < 2:
                    sleep(2 ** (attempt + 1))
            return None
        failures=0
        with ThreadPoolExecutor(max_workers=2) as pool:
            for c,history in zip(pending,pool.map(fetch,pending),strict=True):
                if history is None:
                    failures+=1
                    self.stderr.write(f"{universe[c]}: history unavailable")
                else:
                    saved = DailyHistorySnapshot.objects.create(ins_code=c,**history)
                    process_snapshot(saved)
                    self.stdout.write(f"{universe[c]}: stored {len(history['bars'])} sessions")
        # Also initialize shadow records from already collected histories after deployment.
        for c in sorted(universe):
            if c in existing and c not in pending:
                process_snapshot(existing[c])
        self.stdout.write(f"underlyings={len(universe)} requested={len(pending)} failed={failures}")
        if failures:
            raise CommandError("Some underlying histories unavailable; previous observations retained")
