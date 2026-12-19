"""Bulk options observations; schema based on public oxtapus endpoint catalog."""
import hashlib
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from http.client import HTTPException
from django.core.cache import cache
from backend.tsetmc import parse_price, parse_quantity

SOURCE_URL = "https://cdn.tsetmc.com/api/Instrument/GetInstrumentOptionMarketWatch/0"
MAX_BYTES = 16 * 1024 * 1024

def label(value):
    return value.strip().translate(str.maketrans("يك", "یک")) if isinstance(value, str) else ""

def code(value):
    return value if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 32 and value.strip("0") else None

def normalize(payload):
    pairs = payload.get("instrumentOptMarketWatch") if isinstance(payload, dict) else None
    if not isinstance(pairs, list):
        raise ValueError("Unexpected options envelope")
    rows = {}
    rejected = 0
    conflicts = set()
    for pair in pairs:
        if not isinstance(pair, dict) or not code(pair.get("uaInsCode")) or not label(pair.get("lval30_UA")):
            rejected += 1
            continue
        for suffix, side in (("C", "call"), ("P", "put")):
            identity = code(pair.get("insCode_" + suffix))
            symbol = label(pair.get("lVal18AFC_" + suffix))
            if not identity or not symbol:
                rejected += 1
                continue
            def price(field):
                value = parse_price(pair.get(field))
                return str(value) if value is not None else None
            expiry = pair.get("endDate")
            days = pair.get("remainedDay")
            days = days if type(days) is int else None
            row = {
                "ins_code": identity, "symbol": symbol, "underlying_code": pair["uaInsCode"],
                "underlying": label(pair["lval30_UA"]), "option_type": side,
                "strike_price": price("strikePrice"),
                "expiry_raw": expiry if isinstance(expiry, str) else None,
                "days_remaining_raw": days,
                "expiry_status": "REPORTED_EXPIRED" if days is not None and days < 0 else "REPORTED_UNEXPIRED" if days is not None else "UNKNOWN",
                "last_price": price("pDrCotVal_" + suffix),
                "bid": price("pMeDem_" + suffix), "ask": price("pMeOf_" + suffix),
                "bid_size": parse_quantity(pair.get("qTitMeDem_" + suffix)),
                "ask_size": parse_quantity(pair.get("qTitMeOf_" + suffix)),
                "trade_count": parse_quantity(pair.get("zTotTran_" + suffix)),
                "volume": parse_quantity(pair.get("qTotTran5J_" + suffix)),
                "open_interest": parse_quantity(pair.get("oP_" + suffix)),
                "contract_size": parse_quantity(pair.get("contractSize")),
                "decision": "NOT_READY",
            }
            if identity in rows and rows[identity] != row:
                conflicts.add(identity)
            rows[identity] = row
    for identity in conflicts:
        rows.pop(identity, None)
    rejected += len(conflicts)
    if pairs and not rows:
        raise ValueError("No recognizable option contracts")
    return list(rows.values()), rejected

def snapshot(*, fresh=False):
    key = "options:bulk:v2"
    current = cache.get(key)
    if not fresh and current and (datetime.now(timezone.utc) - datetime.fromisoformat(current["retrieved_at_utc"])).total_seconds() < 60:
        return current, "OBSERVED"
    if cache.add(key + ":lock", True, 30):
        try:
            request = Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.tsetmc.com/", "Accept": "application/json"})
            with urlopen(request, timeout=14) as response:
                body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("Oversized response")
            rows, rejected = normalize(json.loads(body))
            current = {"rows": rows, "rejected": rejected, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                       "response_sha256": hashlib.sha256(body).hexdigest(), "source_url": SOURCE_URL}
            cache.set(key, current, 900)
            return current, "OBSERVED"
        except (OSError, HTTPException, ValueError):
            pass
        finally:
            cache.delete(key + ":lock")
    return (current, "STALE") if current else (None, "UNAVAILABLE")
