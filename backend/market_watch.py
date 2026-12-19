"""A read-only, cached snapshot of the TSETMC market-wide feed."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException
from threading import Lock
from urllib.request import Request, urlopen

from django.core.cache import cache

from backend.tsetmc import parse_price, parse_quantity, source_clock

SOURCE_URL = "https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch"
MAX_BYTES = 8 * 1024 * 1024
REFRESH_SECONDS = 60
MAX_FALLBACK_AGE = 15 * 60
PAGE_SIZE = 50
_cache_lock = Lock()
_CHARS = str.maketrans("يك", "یک")


@dataclass(frozen=True)
class Snapshot:
    rows: list[dict]
    retrieved_at: datetime
    response_sha256: str
    upstream_rows: int


def search_text(value: str) -> str:
    return "".join(value.translate(_CHARS).casefold().replace("\u200c", "").split())


def _source_date(value: object) -> str | None:
    if type(value) is not int or len(str(value)) != 8:
        return None
    try:
        return datetime.strptime(str(value), "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def normalize_market_rows(raw_rows: list) -> list[dict]:
    rows = {}
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        code, symbol = item.get("insCode"), item.get("lva")
        if not isinstance(code, str) or not code.isascii() or not code.isdecimal() or len(code) > 32:
            continue
        if not isinstance(symbol, str) or not symbol.strip() or code in rows:
            continue

        closing = parse_price(item.get("pcl"))
        last = parse_price(item.get("pdv"))
        previous = parse_price(item.get("py"))
        trades = parse_quantity(item.get("ztt"))
        volume = parse_quantity(item.get("qtj"))
        rows[code] = {
            "ins_code": code,
            "symbol": symbol.strip().translate(_CHARS),
            "name": item["lvc"].strip() if isinstance(item.get("lvc"), str) else "",
            "flow": item["flow"] if type(item.get("flow")) is int else None,
            "type_code": item["yVal"] if type(item.get("yVal")) is int else None,
            "instrument_id": item["insID"] if isinstance(item.get("insID"), str) else None,
            "trade_count": trades,
            "volume": volume,
            "last_price": str(last) if last is not None and trades else None,
            "closing_price": str(closing) if closing is not None and trades else None,
            "last_change": float(last / previous - 1) if last and previous and trades else None,
            "source_date": _source_date(item.get("dEven")),
            "source_time": source_clock(item.get("hEven")),
        }
    return list(rows.values())


def _download() -> Snapshot | None:
    request = Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=14) as response:
            if response.headers.get_content_type() != "application/json":
                return None
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            return None
        payload = json.loads(body, parse_float=Decimal)
        raw = payload.get("marketwatch") if isinstance(payload, dict) else None
        if not isinstance(raw, list):
            return None
        rows = normalize_market_rows(raw)
    except (OSError, HTTPException, ValueError):
        return None
    if not rows:
        return None
    return Snapshot(rows, datetime.now(timezone.utc), hashlib.sha256(body).hexdigest(), len(raw))


def market_snapshot(*, bypass_cache=False) -> tuple[Snapshot | None, str]:
    with _cache_lock:
        current = cache.get("tsetmc:market-watch:snapshot")
        if not bypass_cache and current and datetime.now(timezone.utc) - current.retrieved_at < timedelta(seconds=REFRESH_SECONDS):
            return current, "OBSERVED"
        if not cache.get("tsetmc:market-watch:backoff"):
            fresh = _download()
            if fresh:
                cache.set("tsetmc:market-watch:snapshot", fresh, MAX_FALLBACK_AGE)
                return fresh, "OBSERVED"
            cache.set("tsetmc:market-watch:backoff", True, 20)
        if current and datetime.now(timezone.utc) - current.retrieved_at < timedelta(seconds=MAX_FALLBACK_AGE):
            return current, "STALE"
        return None, "UNAVAILABLE"


def page_snapshot(snapshot: Snapshot, *, query: str, flow: int | None, sort: str, page: int) -> dict:
    term = search_text(query)
    matches = [
        row for row in snapshot.rows
        if (flow is None or row["flow"] == flow)
        and (not term or any(term in search_text(row[key]) for key in ("symbol", "name", "ins_code")))
    ]
    if sort == "trades":
        matches.sort(key=lambda row: (-(row["trade_count"] if row["trade_count"] is not None else -1), row["symbol"], row["ins_code"]))
    else:
        matches.sort(key=lambda row: (row["symbol"], row["ins_code"]))
    pages = max(1, (len(matches) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, pages)
    offset = (page - 1) * PAGE_SIZE
    return {
        "rows": matches[offset:offset + PAGE_SIZE],
        "page": page,
        "pages": pages,
        "matched": len(matches),
        "snapshot_instruments": len(snapshot.rows),
        "upstream_rows": snapshot.upstream_rows,
        "flows": sorted({row["flow"] for row in snapshot.rows if row["flow"] is not None}),
        "retrieved_at_utc": snapshot.retrieved_at.isoformat(timespec="seconds"),
        "response_sha256": snapshot.response_sha256,
        "source_url": SOURCE_URL,
        "price_unit": "unverified_native_quote",
        "volume_unit": "instrument_native_quantity",
    }
