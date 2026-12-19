"""Descriptive market liquidity screen. Does not confer trade eligibility."""
from datetime import datetime, timedelta
from types import SimpleNamespace

from backend.options_coverage import identity, same_day
from backend.options_quality import assess
from .engine import eligible, GRACE


def scan_market(source, status, now, lookup, scan_codes=None):
    rows = [r for r in source["rows"] if scan_codes is None or r["underlying_code"] in scan_codes]
    at = datetime.fromisoformat(source["retrieved_at_utc"])
    counts = {i:dict(code=i, symbol=i, total=0, liquid=0, changed=None) for i in sorted(scan_codes or ())}
    for r in rows:
        i = r["underlying_code"]
        item = counts.setdefault(i, dict(code=i, total=0, liquid=0, changed=None))
        item["symbol"] = r["underlying"]
        item["total"] += 1
        if r.get("price_change_seen") and r["price_change_seen"] > (item["changed"] or ""):
            item["changed"] = r["price_change_seen"]
    result = dict(symbols=sorted(counts.values(), key=lambda i:i["symbol"]), total=len(rows), liquid=0, items=[], decision="NOT_READY",
                  status="INSUFFICIENT_DATA", reason="STALE")
    if status != "OBSERVED" or not timedelta(0) <= now - at <= timedelta(seconds=120):
        return result
    if not rows:
        return {**result, "reason": "NO_SYMBOLS"}
    target = at - timedelta(minutes=5)
    prior = lookup(target-GRACE, target)
    if not prior or not same_day(at, prior.retrieved_at):
        return {**result, "reason":"NO_HISTORY"}
    if prior.response_sha256 == source["response_sha256"]:
        return {**result, "reason":"REPEATED"}
    snap = SimpleNamespace(retrieved_at=at, underlying_observations=source.get("underlying_observations"))
    before = {identity(r): r for r in prior.rows}
    items = []
    for row in rows:
        past = before.get(identity(row))
        if not past or not eligible(row, snap) or not eligible(past, prior):
            continue
        trades = row["trade_count"] - past["trade_count"]
        if trades <= 0 or row["volume"] <= past["volume"]:
            continue
        counts[row["underlying_code"]]["liquid"] += 1
        items.append(dict(symbol=row["symbol"], underlying=row["underlying"],
                          underlying_code=row["underlying_code"], ins_code=row["ins_code"],
                          option_type=row["option_type"], trades=trades,
                          spread=assess(row, status)["spread_fraction"]))
    items.sort(key=lambda i: (i["spread"], -i["trades"], i["ins_code"]))
    return {**result, "status":"OBSERVED", "reason":None, "liquid":len(items),
            "items":items[:3], "prior_id":prior.pk}
