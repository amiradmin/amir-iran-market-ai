from django.core.management.base import BaseCommand, CommandError
import json

from backend.instruments import instrument_reference, watchlist_symbols
from backend.market_watch import market_snapshot, search_text, SOURCE_URL
from backend.market_scanner import verified_classification


class Command(BaseCommand):
    help = "Report identity candidates for unmapped watchlist symbols without changing verified references."

    def handle(self, *args, **options):
        snapshot, status = market_snapshot()
        if snapshot is None or status != "OBSERVED":
            raise CommandError("Fresh market watch required for discovery.")
        references = instrument_reference()
        by_code = {row["ins_code"]: row for row in references.values()}
        results = []
        for symbol in watchlist_symbols():
            if symbol in references:
                continue
            matches = [
                {**{key: row.get(key) for key in ("symbol", "name", "ins_code", "flow", "type_code", "instrument_id")},
                 "classification_candidate": verified_classification(row, by_code)}
                for row in snapshot.rows if search_text(row["symbol"]) == search_text(symbol)
            ]
            results.append({"requested_symbol": symbol, "match_count": len(matches), "candidates": matches})
        self.stdout.write(json.dumps({"source_url": SOURCE_URL,
                                     "retrieved_at_utc": snapshot.retrieved_at.isoformat(),
                                     "response_sha256": snapshot.response_sha256,
                                     "unmapped": results}, ensure_ascii=False, indent=2))
