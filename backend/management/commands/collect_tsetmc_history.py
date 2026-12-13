from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError

from backend.instruments import instrument_reference, watchlist_symbols
from backend.models import DailyHistorySnapshot
from backend.tsetmc import fetch_history


class Command(BaseCommand):
    help = "Collect recent completed TSETMC daily OHLCV snapshots for the watchlist."

    def handle(self, *args, **options):
        instruments = instrument_reference()
        symbols = watchlist_symbols()
        today = datetime.now(ZoneInfo("Asia/Tehran")).date()

        def collect(symbol):
            instrument = instruments.get(symbol)
            if instrument is None:
                return None, None
            return instrument["ins_code"], fetch_history(instrument, today)

        missing = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for symbol, (ins_code, history) in zip(symbols, pool.map(collect, symbols), strict=True):
                if history is None:
                    missing.append(symbol)
                    continue
                DailyHistorySnapshot.objects.create(ins_code=ins_code, **history)
                self.stdout.write(f"{symbol}: stored {len(history['bars'])} sessions")
        if missing:
            raise CommandError(f"No usable history for {', '.join(missing)}")
