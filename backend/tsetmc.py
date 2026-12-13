"""Read-only access to the verified TSETMC daily closing-price list."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from urllib.request import Request, urlopen

DAILY_LIST = "https://cdn.tsetmc.com/api/ClosingPrice/GetClosingPriceDailyList"
MAX_RESPONSE_BYTES = 64 * 1024


def _quantity(value: object) -> int | None:
    if type(value) is int and 0 <= value <= 2**53 - 1:
        return value
    if type(value) is float and 0 <= value <= 2**53 - 1 and value.is_integer():
        return int(value)
    return None


def latest_session(payload: object, ins_code: str, today: date) -> dict | None:
    """Select the latest prior, traded session with verified identity and quantities."""
    if not isinstance(payload, dict) or not isinstance(payload.get("closingPriceDaily"), list):
        return None

    sessions = []
    for row in payload["closingPriceDaily"]:
        if not isinstance(row, dict) or row.get("insCode") != ins_code:
            continue
        raw_date = row.get("dEven")
        if type(raw_date) is not int or len(str(raw_date)) != 8:
            continue
        try:
            session_date = datetime.strptime(str(raw_date), "%Y%m%d").date()
        except ValueError:
            continue

        volume = _quantity(row.get("qTotTran5J"))
        trades = _quantity(row.get("zTotTran"))
        if session_date >= today or not volume or not trades:
            continue

        raw_time = row.get("hEven")
        source_time = None
        if type(raw_time) is int and 0 < raw_time <= 235959:
            candidate = f"{raw_time:06d}"
            if int(candidate[2:4]) < 60 and int(candidate[4:]) < 60:
                source_time = f"{candidate[:2]}:{candidate[2:4]}:{candidate[4:]}"
        sessions.append({
            "session_date": session_date.isoformat(),
            "source_time": source_time,
            "volume": volume,
            "trade_count": trades,
        })

    return max(sessions, key=lambda row: row["session_date"], default=None)


def fetch_session(symbol: str, instrument: dict | None, today: date) -> dict:
    if instrument is None:
        return {"symbol": symbol, "status": "unmapped"}

    ins_code = instrument["ins_code"]
    url = f"{DAILY_LIST}/{ins_code}/5"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=6) as response:
            if response.headers.get_content_type() != "application/json":
                return {"symbol": symbol, "status": "unavailable"}
            body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            return {"symbol": symbol, "status": "unavailable"}
        retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        session = latest_session(json.loads(body), ins_code, today)
    except (OSError, ValueError):
        return {"symbol": symbol, "status": "unavailable"}

    if session is None:
        return {"symbol": symbol, "status": "unavailable"}

    return {
        "symbol": symbol,
        "status": "ok",
        "source_url": url,
        "retrieved_at_utc": retrieved_at,
        "volume_unit": instrument["volume_unit"],
        **session,
    }
