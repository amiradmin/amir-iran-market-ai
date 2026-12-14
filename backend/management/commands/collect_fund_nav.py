from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from backend.instruments import instrument_reference
from backend.fund_intelligence import PROFILES
from backend.models import FundNavObservation
from backend.tsetmc import parse_price, source_clock
from backend.management.commands.probe_fund_nav import probe


def normalize(result, today):
    sample = result.get("sample")
    if result.get("status") != "OBSERVED_UNVERIFIED" or result.get("content_type") != "application/json" or not isinstance(sample, dict):
        return None
    if sample.get("insCode") != result["ins_code"]:
        return None
    day = sample.get("deven")
    clock = source_clock(sample.get("hEven"))
    if type(day) is not int or len(str(day)) != 8 or not clock:
        return None
    try:
        session = datetime.strptime(str(day), "%Y%m%d").date()
    except ValueError:
        return None
    if session > today:
        return None
    redemption = parse_price(sample.get("pRedTran"))
    subscription = parse_price(sample.get("pSubTran"))
    if redemption is None or subscription is None:
        return None
    return dict(ins_code=result["ins_code"], retrieved_at=datetime.fromisoformat(result["retrieved_at_utc"]),
                source_url=result["source_url"], response_sha256=result["response_sha256"],
                session_date=session, source_clock=clock, redemption=str(redemption), subscription=str(subscription))


class Command(BaseCommand):
    help = "Collect dated provider NAV fields without inferring currency or market premium."

    def add_arguments(self, parser):
        parser.add_argument("--symbol", action="append")
        parser.add_argument("--attempts", type=int, default=3)

    def handle(self, *args, **options):
        attempts = options["attempts"]
        if not 1 <= attempts <= 5:
            raise CommandError("--attempts must be between 1 and 5")
        refs = instrument_reference()
        selected = options["symbol"] or list(PROFILES)
        jobs = [(s, refs[s]) for s in dict.fromkeys(selected) if s in PROFILES and s in refs]
        if not jobs:
            raise CommandError("No mapped fund selected")
        today = datetime.now(ZoneInfo("Asia/Tehran")).date()
        def collect(job):
            symbol, instrument = job
            for attempt in range(attempts):
                result = probe(symbol, instrument)
                normalized = normalize(result, today)
                if normalized:
                    return normalized, None
                if attempt + 1 < attempts:
                    sleep(2 ** attempt)
            return None, result.get("error", "rejected schema, date or identity")
        failed = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            for (symbol, _), (data, error) in zip(jobs, pool.map(collect, jobs), strict=True):
                if data is None:
                    failed.append(symbol)
                    self.stderr.write(f"{symbol}: {error}; previous observations retained")
                    continue
                FundNavObservation.objects.create(**data)
                self.stdout.write(f"{symbol}: stored {data['session_date']} {data['source_clock']} redemption={data['redemption']} subscription={data['subscription']}")
        if failed:
            raise CommandError("No usable NAV response for " + ", ".join(failed))
