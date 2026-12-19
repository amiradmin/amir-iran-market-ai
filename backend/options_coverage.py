"""Audit paired retrievals only. Neither endpoint proves a fill or a fresh quote."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.options_quality import positive

HORIZONS = (5, 15, 30)
TOLERANCE = timedelta(seconds=90)
TEHRAN = ZoneInfo("Asia/Tehran")


def same_day(a, b):
    return a.astimezone(TEHRAN).date() == b.astimezone(TEHRAN).date()


def base_available(row, observations, at):
    try:
        stamp = datetime.fromisoformat(observations.get("retrieved_at_utc"))
        base = observations["rows"][row["underlying_code"]]
        return (stamp.tzinfo is not None and same_day(stamp, at)
                and abs(stamp - at) <= TOLERANCE
                and positive(base.get("last_price")) is not None)
    except (KeyError, AttributeError, TypeError, ValueError):
        return False


def issue(row, observations, at):
    bid, ask = positive(row.get("bid")), positive(row.get("ask"))
    if bid is None or ask is None or ask < bid:
        return "QUOTE"
    if not positive(row.get("bid_size")) or not positive(row.get("ask_size")):
        return "SIZE"
    if row.get("expiry_status") != "REPORTED_UNEXPIRED" or not row.get("expiry_raw"):
        return "EXPIRY"
    if not base_available(row, observations, at):
        return "BASE"
    return None


def identity(row):
    return tuple(row.get(k) for k in (
        "ins_code", "underlying_code", "option_type", "expiry_raw", "strike_price"
    ))


def audit(rows, source, status, now, lookup):
    at = datetime.fromisoformat(source["retrieved_at_utc"])
    result = {"decision": "NOT_READY", "status": "INSUFFICIENT_DATA",
              "counts": {}, "windows": [], "usable": 0}
    if status != "OBSERVED" or not timedelta(0) <= now - at <= timedelta(seconds=120):
        result["reason"] = "CLOCK_OR_AGE"
        return result
    current = set()
    for row in rows:
        reason = issue(row, source.get("underlying_observations"), at)
        row["coverage_issue"] = reason
        if reason:
            counts = result["counts"]
            counts[reason] = counts.get(reason, 0) + 1
        else:
            current.add(identity(row))
    result["usable"] = len(current)
    if not current:
        return result
    for minutes in HORIZONS:
        target = at - timedelta(minutes=minutes)
        prior = lookup(target - TOLERANCE, target)
        window = {"minutes": minutes, "pairs": 0, "snapshot_id": None}
        result["windows"].append(window)
        if not prior or not same_day(at, prior.retrieved_at):
            continue
        matched = {identity(r) for r in prior.rows if identity(r) in current
                   and not issue(r, prior.underlying_observations, prior.retrieved_at)}
        window.update(snapshot_id=prior.pk, retrieved_at_utc=prior.retrieved_at.isoformat(),
                      pairs=len(matched), repeated_payload=prior.response_sha256 == source["response_sha256"])
    if any(w["pairs"] for w in result["windows"]):
        result["status"] = "PAIRS_OBSERVED"
    return result
