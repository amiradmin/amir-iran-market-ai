from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from backend.tsetmc import fetch_session

WATCHLIST = Path(__file__).resolve().parents[1] / "config" / "watchlist.json"


def watchlist_symbols() -> list[str]:
    return json.loads(WATCHLIST.read_text(encoding="utf-8"))


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


@require_GET
@never_cache
def database_health(request: HttpRequest) -> JsonResponse:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'")
            extension = cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"status": "unavailable", "reason": "database_check_failed"}, status=503)

    if extension is None:
        return JsonResponse(
            {"status": "unavailable", "reason": "timescaledb_extension_missing"},
            status=503,
        )
    return JsonResponse({"status": "ok", "timescaledb_version": extension[0]})


@require_GET
def watchlist(request: HttpRequest) -> JsonResponse:
    return JsonResponse(watchlist_symbols(), safe=False)


@require_GET
@never_cache
def watchlist_market_data(request: HttpRequest) -> JsonResponse:
    references = json.loads(WATCHLIST.with_name("tsetmc_instruments.json").read_text(encoding="utf-8"))
    instruments = {row["symbol"]: row for row in references}
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(
            lambda symbol: fetch_session(symbol, instruments.get(symbol), today),
            watchlist_symbols(),
        ))
    return JsonResponse(rows, safe=False)
