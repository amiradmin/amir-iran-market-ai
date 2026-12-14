from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from backend.decision_store import latest_snapshots
from backend.instruments import instrument_reference
from backend.market_daily import fetch_market_day
from backend.market_scanner import verified_classification
from backend.market_watch import market_snapshot
from backend.models import DailyHistorySnapshot, MarketDailySnapshot
from backend.tsetmc import fetch_history
from backend.strategies import TREND_WINDOW


class Command(BaseCommand):
    help = "Collect the bulk history needed for market-wide research, checking dated per-symbol anchors."

    def add_arguments(self, parser):
        parser.add_argument("--sessions", type=int, default=45)
        parser.add_argument("--top-up", action="store_true", help="Try verified per-symbol history for short windows.")

    def handle(self, *args, **options):
        limit = options["sessions"]
        if not TREND_WINDOW <= limit <= 120:
            raise CommandError(f"--sessions must be between {TREND_WINDOW} and 120")
        now = timezone.now()
        today = now.astimezone(ZoneInfo("Asia/Tehran")).date()
        references = instrument_reference()
        snapshots = latest_snapshots([row["ins_code"] for row in references.values()], now)
        anchors = {}
        for code, snapshot in snapshots.items():
            for bar in snapshot.bars[-limit:]:
                day = date.fromisoformat(bar["session_date"])
                if day < today:
                    anchors.setdefault(day, {})[code] = bar
        selected = sorted(anchors)[-limit:]
        if len(selected) < TREND_WINDOW:
            raise CommandError("Collect the per-instrument daily history before collecting market history.")

        existing = set(MarketDailySnapshot.objects.filter(session_date__in=selected)
                       .values_list("session_date", flat=True))
        days = [day for day in selected if day not in existing]
        self.stdout.write(f"Collecting {len(days)} dates; reusing {len(existing)} verified snapshots.")

        missing = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for day, result in zip(days, pool.map(lambda day: fetch_market_day(day, today, anchors[day]), days), strict=True):
                if result is None:
                    missing.append(day.isoformat())
                    continue
                MarketDailySnapshot.objects.create(**result)
                self.stdout.write(f"{day}: stored {len(result['bars'])} instruments, matched {len(result['anchor_codes'])} dated anchors")
        if options["top_up"]:
            self.top_up(selected, references, today)
        if missing:
            raise CommandError(f"No verified bulk response for {', '.join(missing)}")


    def top_up(self, selected: list[date], references: dict, today: date) -> None:
        snapshot, status = market_snapshot()
        if snapshot is None or status != "OBSERVED":
            raise CommandError("A fresh market-watch retrieval is required for history top-up.")
        by_code = {row["ins_code"]: row for row in references.values()}
        day_rows = list(MarketDailySnapshot.objects.filter(session_date__in=selected)
                        .order_by("session_date", "-retrieved_at", "-pk")
                        .distinct("session_date"))
        universe = [row for row in snapshot.rows if verified_classification(row, by_code)]
        existing = latest_snapshots([row["ins_code"] for row in universe], timezone.now())
        candidates = [
            row for row in universe
            if row["ins_code"] not in by_code
            and sum(row["ins_code"] in day.bars for day in day_rows) < TREND_WINDOW
            and (row["ins_code"] not in existing or len(existing[row["ins_code"]].bars) < TREND_WINDOW)
        ]
        self.stdout.write(f"Attempting individual history for {len(candidates)} short windows.")

        def collect(row):
            instrument = {"ins_code": row["ins_code"], "volume_unit": "shares"}
            return fetch_history(instrument, today) or fetch_history(instrument, today)

        with ThreadPoolExecutor(max_workers=2) as pool:
            for row, history in zip(candidates, pool.map(collect, candidates), strict=True):
                count = len(history["bars"]) if history else 0
                if count >= TREND_WINDOW:
                    DailyHistorySnapshot.objects.create(ins_code=row["ins_code"], **history)
                    self.stdout.write(f"{row['symbol']}: stored {count} validated individual sessions")
                elif history is None:
                    self.stdout.write(f"{row['symbol']}: individual source unavailable")
                else:
                    self.stdout.write(f"{row['symbol']}: insufficient individual history ({count} valid rows)")
