from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from backend.decision_store import latest_snapshots
from backend.instruments import instrument_reference
from backend.market_daily import fetch_market_day
from backend.models import MarketDailySnapshot
from backend.intelligence import VOLUME_LOOKBACK


class Command(BaseCommand):
    help = "Collect the bulk history needed for market-wide research, checking dated per-symbol anchors."

    def handle(self, *args, **options):
        now = timezone.now()
        today = now.astimezone(ZoneInfo("Asia/Tehran")).date()
        references = instrument_reference()
        snapshots = latest_snapshots([row["ins_code"] for row in references.values()], now)
        anchors = {}
        for code, snapshot in snapshots.items():
            for bar in snapshot.bars[-(VOLUME_LOOKBACK + 1):]:
                day = date.fromisoformat(bar["session_date"])
                if day < today:
                    anchors.setdefault(day, {})[code] = bar
        days = sorted(anchors)[-(VOLUME_LOOKBACK + 1):]
        if len(days) < VOLUME_LOOKBACK + 1:
            raise CommandError("Collect the per-instrument daily history before collecting market history.")

        missing = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            for day, result in zip(days, pool.map(lambda day: fetch_market_day(day, today, anchors[day]), days), strict=True):
                if result is None:
                    missing.append(day.isoformat())
                    continue
                MarketDailySnapshot.objects.create(**result)
                self.stdout.write(f"{day}: stored {len(result['bars'])} instruments, matched {len(result['anchor_codes'])} dated anchors")
        if missing:
            raise CommandError(f"No verified bulk response for {', '.join(missing)}")
