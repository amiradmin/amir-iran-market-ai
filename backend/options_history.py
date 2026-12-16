from datetime import datetime, timezone
from django.db import DatabaseError
from backend.models import OptionsSnapshot
from backend.options_feed import snapshot

def collect_once():
    source, status = snapshot()
    if status != "OBSERVED" or not source or not source["rows"]:
        return None
    record, created = OptionsSnapshot.objects.get_or_create(
        retrieved_at=datetime.fromisoformat(source["retrieved_at_utc"]),
        defaults={k: source[k] for k in ("source_url", "response_sha256", "rejected", "rows")},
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
    }, "OBSERVED" if age <= 120 else "STALE"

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
            "snapshot_age_seconds": round(age), "exchange_session_status": "UNVERIFIED"}
