from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from backend.instruments import watchlist_symbols
from backend.market_watch import market_snapshot, SOURCE_URL
from backend.options_scanner import discover

@require_GET
@never_cache
def scan(request):
    symbols = list(dict.fromkeys(request.GET.getlist("symbol")))
    kind = request.GET.get("type", "both")
    if len(symbols) > 50 or any(s not in watchlist_symbols() for s in symbols) or kind not in ("call", "put", "both"):
        return JsonResponse({"error": "INVALID_OPTIONS_FILTER"}, status=400)
    if not symbols:
        return JsonResponse({"status": "NO_SELECTION", "rows": [], "decision": "NOT_READY"})
    snapshot, status = market_snapshot()
    if snapshot is None:
        return JsonResponse({"status": status, "rows": [], "decision": "NOT_READY"}, status=503)
    return JsonResponse({
        "status": status, "decision": "NOT_READY", "chain_status": "UNVERIFIED",
        "rows": discover(snapshot.rows, symbols, kind),
        "retrieved_at_utc": snapshot.retrieved_at.isoformat(),
        "response_sha256": snapshot.response_sha256, "source_url": SOURCE_URL,
        "price_unit": "unverified_native_quote",
    })
