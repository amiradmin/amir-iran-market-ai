from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from backend.instruments import instrument_reference, watchlist_symbols
from backend.intelligence import summarize_history
from backend.models import DailyHistorySnapshot
from backend.tsetmc import fetch_session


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
    instruments = instrument_reference()
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(
            lambda symbol: fetch_session(symbol, instruments.get(symbol), today),
            watchlist_symbols(),
        ))
    return JsonResponse(rows, safe=False)


@require_GET
@never_cache
def intelligence(request: HttpRequest) -> JsonResponse:
    instruments = instrument_reference()
    symbols = watchlist_symbols()
    codes = [instruments[symbol]["ins_code"] for symbol in symbols if symbol in instruments]
    snapshots = {
        snapshot.ins_code: snapshot
        for snapshot in DailyHistorySnapshot.objects.filter(ins_code__in=codes)
        .order_by("ins_code", "-retrieved_at", "-pk")
        .distinct("ins_code")
    }
    findings = []
    for symbol in symbols:
        snapshot = snapshots.get(instruments.get(symbol, {}).get("ins_code"))
        facts = summarize_history(snapshot.bars if snapshot else [])
        findings.append({
            "symbol": symbol,
            **facts,
            "history": snapshot.bars if snapshot else [],
            "source": {
                "url": snapshot.source_url,
                "retrieved_at_utc": snapshot.retrieved_at.isoformat(timespec="seconds"),
                "response_sha256": snapshot.response_sha256,
                "volume_unit": snapshot.volume_unit,
                "price_unit": "unverified_native_quote",
            } if snapshot else None,
        })
    return JsonResponse({
        "symbols": findings,
        "market_regime": "INSUFFICIENT_DATA",
        "forecast": "NOT_READY",
        "decision": "NOT_READY",
        "historical_evaluation": "INSUFFICIENT_DATA",
    })


@require_GET
@never_cache
def market_watch(request: HttpRequest) -> JsonResponse:
    from backend.market_watch import market_snapshot, page_snapshot

    query = request.GET.get("q", "")
    sort = request.GET.get("sort", "trades")
    try:
        page = int(request.GET.get("page", "1"))
        flow = int(request.GET["flow"]) if "flow" in request.GET else None
    except ValueError:
        return JsonResponse({"error": "INVALID_MARKET_FILTER"}, status=400)
    if not 1 <= page <= 10000 or len(query) > 100 or sort not in ("trades", "symbol"):
        return JsonResponse({"error": "INVALID_MARKET_FILTER"}, status=400)

    snapshot, status = market_snapshot()
    if snapshot is None:
        return JsonResponse({"status": status}, status=503)
    return JsonResponse({
        "status": status,
        **page_snapshot(snapshot, query=query, flow=flow, sort=sort, page=page),
    })
