"""Inspect candidate ETF NAV responses without treating unverified fields as valuations."""
import hashlib
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor

from django.core.management.base import BaseCommand, CommandError
from backend.instruments import instrument_reference
from backend.fund_intelligence import PROFILES

SOURCE = "https://cdn.tsetmc.com/api/Fund/GetETFByInsCode"
MAX_BYTES = 256 * 1024


def probe(symbol, instrument):
    code = instrument["ins_code"]
    url = f"{SOURCE}/{code}"
    result = {"symbol": symbol, "ins_code": code, "source_url": url}
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urlopen(request, timeout=30) as response:
            result["http_status"] = response.status
            result["content_type"] = response.headers.get_content_type()
            body = response.read(MAX_BYTES + 1)
        result["retrieved_at_utc"] = datetime.now(timezone.utc).isoformat()
        if len(body) > MAX_BYTES:
            raise ValueError("response exceeds size limit")
        result["response_sha256"] = hashlib.sha256(body).hexdigest()
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("unexpected envelope")
        etf = payload.get("etf")
        result["envelope_keys"] = sorted(payload)
        result["sample"] = etf if isinstance(etf, dict) else etf[:2] if isinstance(etf, list) else None
        result["status"] = "OBSERVED_UNVERIFIED" if result["sample"] else "EMPTY"
    except (OSError, ValueError, TypeError) as exc:
        result.update(status="UNAVAILABLE", error=str(exc))
    return result


class Command(BaseCommand):
    help = "Probe the candidate TSETMC ETF valuation endpoint without storing or activating NAV."

    def add_arguments(self, parser):
        parser.add_argument("--symbol", action="append", help="Repeat to select specific mapped funds.")

    def handle(self, *args, **options):
        references = instrument_reference()
        selected = options["symbol"] or list(PROFILES)
        jobs = [(s, references[s]) for s in dict.fromkeys(selected) if s in PROFILES and s in references]
        if not jobs:
            raise CommandError("No mapped fund selected")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda job: probe(*job), jobs))
        self.stdout.write(json.dumps(results, ensure_ascii=False, indent=2))
