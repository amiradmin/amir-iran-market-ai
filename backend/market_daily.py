"""Date-scoped TSETMC closing history reconciled with independently stored records."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from http.client import HTTPException
from urllib.request import Request, urlopen

from backend.tsetmc import historical_bars

SOURCE = "https://cdn.tsetmc.com/api/ClosingPrice/GetInstrmentsHistoryInDay"
ENVELOPE = "closingPriceDailyHistoryWithInstDetails"
MAX_BYTES = 4 * 1024 * 1024


def normalize_daily_market(payload: object, day: date, today: date) -> dict:
    if day >= today or not isinstance(payload, dict) or not isinstance(payload.get(ENVELOPE), list):
        return {}
    raw_date = int(day.strftime("%Y%m%d"))
    bars = {}
    seen = set()
    for raw in payload[ENVELOPE]:
        if not isinstance(raw, dict):
            continue
        provider_code = raw.get("insCode")
        if type(provider_code) not in (int, str):
            continue
        code = str(provider_code)
        if not code.isascii() or not code.isdecimal() or len(code) > 32:
            continue
        if code in seen:
            bars.pop(code, None)
            continue
        seen.add(code)
        if type(raw.get("dEven")) is not int or raw["dEven"] not in (0, raw_date):
            continue
        candidate = {**raw, "insCode": code, "dEven": raw_date}
        parsed = historical_bars({"closingPriceDaily": [candidate]}, code, today)
        if parsed:
            bars[code] = {**parsed[0], "source_date_raw": raw["dEven"]}
    return bars


def matching_anchors(bars: dict, expected: dict) -> list[str]:
    price_fields = ("open", "high", "low", "close")
    counts = ("volume", "trade_count")
    return [
        code for code, anchor in expected.items()
        if code in bars and all(Decimal(bars[code][key]) == Decimal(anchor[key]) for key in price_fields)
        and all(bars[code][key] == anchor[key] for key in counts)
    ]


def fetch_market_day(day: date, today: date, anchors: dict) -> dict | None:
    url = f"{SOURCE}/{day:%Y%m%d}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=14) as response:
            if response.headers.get_content_type() != "application/json":
                return None
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            return None
        bars = normalize_daily_market(json.loads(body, parse_float=Decimal), day, today)
    except (OSError, HTTPException, ValueError):
        return None

    matched = matching_anchors(bars, anchors)
    if not matched:
        return None
    return {
        "session_date": day,
        "retrieved_at": datetime.now(timezone.utc),
        "source_url": url,
        "response_sha256": hashlib.sha256(body).hexdigest(),
        "anchor_codes": matched,
        "bars": bars,
    }
