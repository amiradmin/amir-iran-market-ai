"""Descriptive quote quality, not an eligibility or trading signal."""
from decimal import Decimal, InvalidOperation

def positive(value):
    try:
        x = Decimal(str(value))
        return x if x.is_finite() and x > 0 else None
    except (InvalidOperation, ValueError):
        return None

def assess(row, status):
    flags = ["SESSION_UNVERIFIED", "QUOTE_FRESHNESS_UNVERIFIED"]
    if status != "OBSERVED":
        flags.append("STALE_SNAPSHOT")
    bid, ask = positive(row.get("bid")), positive(row.get("ask"))
    spread = None
    if bid is None or ask is None:
        flags.append("MISSING_TWO_SIDED_QUOTE")
    elif ask < bid:
        flags.append("CROSSED_QUOTE")
    else:
        spread = float((ask - bid) / ((ask + bid) / 2))
        if spread > 0.05:
            flags.append("WIDE_SPREAD_RESEARCH_THRESHOLD")
    if not row.get("bid_size") or not row.get("ask_size"):
        flags.append("MISSING_OR_ZERO_QUOTE_SIZE")
    traded = bool(row.get("trade_count") and row.get("volume") and positive(row.get("last_price")))
    if not traded:
        flags.append("NO_CONFIRMED_TRADE_IN_REPORTED_FIELDS")
    if row.get("expiry_status") != "REPORTED_UNEXPIRED":
        flags.append("EXPIRY_UNCONFIRMED_OR_EXPIRED")
    if row.get("open_interest") is None:
        flags.append("OPEN_INTEREST_MISSING")
    elif row["open_interest"] == 0:
        flags.append("OPEN_INTEREST_ZERO")
    return {"flags": flags, "spread_fraction": spread,
            "last_trade_price": row.get("last_price") if traded else None,
            "decision": "NOT_READY"}
