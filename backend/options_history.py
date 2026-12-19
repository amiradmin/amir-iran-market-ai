from datetime import datetime, timezone
from django.db import DatabaseError
from backend.models import OptionsSnapshot
from backend.options_feed import snapshot
from backend.market_watch import market_snapshot, SOURCE_URL as MARKET_URL

def collect_once():
    source, status = snapshot(fresh=True)
    if status != "OBSERVED" or not source or not source["rows"]:
        return None
    observed, market_status = market_snapshot(bypass_cache=True)
    underlying = {}
    if observed and market_status == 'OBSERVED':
        wanted = {r['underlying_code'] for r in source['rows']}
        underlying = {'retrieved_at_utc': observed.retrieved_at.isoformat(), 'source_url': MARKET_URL,
                      'response_sha256': observed.response_sha256, 'rows': {r['ins_code']: r for r in observed.rows if r['ins_code'] in wanted}}
    from backend.intraday.observations import annotate, venue
    at = datetime.fromisoformat(source["retrieved_at_utc"])
    previous = OptionsSnapshot.objects.filter(retrieved_at__lt=at).only("retrieved_at", "rows").first()
    rows = annotate(source["rows"], at, previous)
    underlying["venues"] = {flow:venue(flow) for flow in ("1","2")}
    record, created = OptionsSnapshot.objects.get_or_create(
        retrieved_at=at,
        defaults={**{k: source[k] for k in ("source_url", "response_sha256", "rejected")}, "rows":rows, "underlying_observations": underlying},
    )
    return record, created

def latest():
    try:
        record = OptionsSnapshot.objects.first()
    except DatabaseError:
        return None, "UNAVAILABLE"
    if record is None:
        return None, "UNAVAILABLE"
    age = max(0, (datetime.now(timezone.utc) - record.retrieved_at).total_seconds())
    if age > 900:
        return None, "UNAVAILABLE"
    return {
        "rows": record.rows, "retrieved_at_utc": record.retrieved_at.isoformat(),
        "response_sha256": record.response_sha256, "source_url": record.source_url,
        "rejected": record.rejected, "snapshot_id": record.pk,
        "snapshot_age_seconds": round(age),
        "underlying_observations": record.underlying_observations,
        "venues": (record.underlying_observations or {}).get("venues", {}),
    }, "OBSERVED" if age <= 120 else "STALE"

def processing():
    from backend.intraday.models import ReturnLearner
    from backend.intraday.returns import VERSION
    try:
        state = ReturnLearner.objects.filter(name=VERSION).first()
        return state.stats.get("cycle") if state else None
    except DatabaseError:
        return None


def health():
    try:
        record = OptionsSnapshot.objects.defer("rows").first()
    except DatabaseError:
        return {"status": "UNAVAILABLE", "reason": "DATABASE_ERROR"}
    if not record:
        return {"status": "UNAVAILABLE", "reason": "NO_SNAPSHOTS"}
    age = max(0, (datetime.now(timezone.utc) - record.retrieved_at).total_seconds())
    return {"status": "OBSERVED" if age <= 120 else "STALE" if age <= 900 else "UNAVAILABLE",
            "latest_snapshot_id": record.pk, "retrieved_at_utc": record.retrieved_at.isoformat(),
            "snapshot_age_seconds": round(age), "exchange_session_status": "UNVERIFIED", "processing": processing()}
