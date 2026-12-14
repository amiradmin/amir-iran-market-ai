"""Read-only access to the verified TSETMC daily closing-price list."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from http.client import HTTPException
from urllib.request import Request, urlopen

DAILY_LIST = "https://cdn.tsetmc.com/api/ClosingPrice/GetClosingPriceDailyList"
MAX_RESPONSE_BYTES = 64 * 1024
HISTORY_REQUEST_ROWS = 120
DAILY_SOCKET_TIMEOUT = 30
logger = logging.getLogger(__name__)


def parse_quantity(value: object) -> int | None:
    if type(value) is int and 0 <= value <= 2**53 - 1:
        return value
    if type(value) is Decimal and not value.is_finite():
        return None
    if type(value) in (float, Decimal) and 0 <= value <= 2**53 - 1 and value == int(value):
        return int(value)
    return None


def _traded_sessions(payload: object, ins_code: str, today: date) -> list:
    if not isinstance(payload, dict) or not isinstance(payload.get("closingPriceDaily"), list):
        return []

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

        volume = parse_quantity(row.get("qTotTran5J"))
        trades = parse_quantity(row.get("zTotTran"))
        if session_date >= today or not volume or not trades:
            continue

        sessions.append((row, {
            "session_date": session_date.isoformat(),
            "source_time": source_clock(row.get("hEven")),
            "volume": volume,
            "trade_count": trades,
        }))

    return sessions


def latest_session(payload: object, ins_code: str, today: date) -> dict | None:
    """Select the latest prior, traded session with verified identity and quantities."""
    return max(
        (session for _, session in _traded_sessions(payload, ins_code, today)),
        key=lambda row: row["session_date"],
        default=None,
    )


def parse_price(value: object) -> Decimal | None:
    if type(value) not in (int, float, Decimal):
        return None
    price = Decimal(str(value))
    if not price.is_finite() or not 0 < price <= 2**53 - 1:
        return None
    return price


def historical_bars(payload: object, ins_code: str, today: date) -> list[dict]:
    """Preserve provider daily OHLCV in its native quote scale."""
    by_date: dict[str, dict] = {}
    seen_dates: set[str] = set()
    for raw, session in _traded_sessions(payload, ins_code, today):
        day = session["session_date"]
        if day in seen_dates:
            by_date.pop(day, None)
            continue
        seen_dates.add(day)

        opening, high, low, closing = (
            parse_price(raw.get(field)) for field in ("priceFirst", "priceMax", "priceMin", "pClosing")
        )
        if None in (opening, high, low, closing) or not (low <= opening <= high and low <= closing <= high):
            continue
        previous = parse_price(raw.get("priceYesterday"))
        by_date[day] = {
            **session,
            "source_date_raw": raw["dEven"],
            "source_time_raw": raw.get("hEven") if type(raw.get("hEven")) is int else None,
            "open": str(opening),
            "high": str(high),
            "low": str(low),
            "close": str(closing),
            "previous_close_reference": str(previous) if previous is not None else None,
        }
    return [by_date[day] for day in sorted(by_date)]


def _fetch_daily(ins_code: str, limit: int) -> tuple[str, bytes] | None:
    url = f"{DAILY_LIST}/{ins_code}/{limit}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=DAILY_SOCKET_TIMEOUT) as response:
            if response.headers.get_content_type() != "application/json":
                logger.warning("TSETMC non-JSON response: instrument=%s limit=%s", ins_code, limit)
                return None
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except (OSError, HTTPException) as exc:
        logger.warning("TSETMC request failed: instrument=%s limit=%s error=%s", ins_code, limit, exc)
        return None
    if len(body) > MAX_RESPONSE_BYTES:
        logger.warning("TSETMC response exceeded byte limit: instrument=%s limit=%s", ins_code, limit)
        return None
    return url, body


def fetch_history(instrument: dict, today: date) -> dict | None:
    result = _fetch_daily(instrument["ins_code"], HISTORY_REQUEST_ROWS)
    if result is None:
        return None
    url, body = result
    retrieved_at = datetime.now(timezone.utc)
    try:
        payload = json.loads(body, parse_float=Decimal)
        bars = historical_bars(payload, instrument["ins_code"], today)
    except ValueError as exc:
        logger.warning("TSETMC invalid history JSON: instrument=%s error=%s", instrument["ins_code"], exc)
        return None
    if not bars:
        logger.warning("TSETMC no validated historical bars: instrument=%s", instrument["ins_code"])
        return None
    return {
        "source_url": url,
        "retrieved_at": retrieved_at,
        "response_sha256": hashlib.sha256(body).hexdigest(),
        "volume_unit": instrument["volume_unit"],
        "bars": bars,
    }


def fetch_session(symbol: str, instrument: dict | None, today: date) -> dict:
    if instrument is None:
        return {"symbol": symbol, "status": "unmapped"}

    ins_code = instrument["ins_code"]
    result = _fetch_daily(ins_code, 5)
    if result is None:
        return {"symbol": symbol, "status": "unavailable"}
    url, body = result
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        session = latest_session(json.loads(body), ins_code, today)
    except ValueError:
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


def source_clock(raw_time: object) -> str | None:
    if type(raw_time) is not int or not 0 < raw_time <= 235959:
        return None
    clock = f"{raw_time:06d}"
    if int(clock[2:4]) >= 60 or int(clock[4:]) >= 60:
        return None
    return f"{clock[:2]}:{clock[2:4]}:{clock[4:]}"
