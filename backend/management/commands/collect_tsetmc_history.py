from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from time import sleep
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError

from backend.instruments import instrument_reference, watchlist_symbols
from backend.models import DailyHistorySnapshot
from backend.tsetmc import fetch_history


class Command(BaseCommand):
    help = "Collect recent completed TSETMC daily OHLCV snapshots for the watchlist."

    def add_arguments(self, parser):
        parser.add_argument("--attempts", type=int, default=3)

    def handle(self, *args, **options):
        attempts = options["attempts"]
        if not 1 <= attempts <= 5:
            raise CommandError("--attempts must be between 1 and 5")
        instruments = instrument_reference()
        symbols = watchlist_symbols()
        today = datetime.now(ZoneInfo("Asia/Tehran")).date()

        def collect(symbol):
            instrument = instruments.get(symbol)
            if instrument is None:
                return None, None
            for attempt in range(attempts):
                history = fetch_history(instrument, today)
                if history is not None:
                    return instrument["ins_code"], history
                if attempt + 1 < attempts:
                    sleep(2 ** attempt)
            return instrument["ins_code"], None

        missing = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            for symbol, (ins_code, history) in zip(symbols, pool.map(collect, symbols), strict=True):
                if history is None:
                    self.stderr.write(f"{symbol}: unavailable after bounded retries; previous snapshots retained")
                    missing.append(symbol)
                    continue
                DailyHistorySnapshot.objects.create(ins_code=ins_code, **history)
                self.stdout.write(f"{symbol}: stored {len(history['bars'])} sessions")
        if missing:
            raise CommandError(f"No usable history for {', '.join(missing)}")
