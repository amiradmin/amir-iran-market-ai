from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from backend.options_feed import code
from backend.options_history import latest, health
from backend.options_quality import assess

@require_GET
@never_cache
def scan(request):
    selected = set(request.GET.getlist("underlying"))
    kind = request.GET.get("type", "both")
    if len(selected) > 500 or any(not code(s) for s in selected) or kind not in ("call", "put", "both"):
        return JsonResponse({"error": "INVALID_OPTIONS_FILTER"}, status=400)
    source, status = latest()
    if source is None:
        return JsonResponse({"status": status, "universe": [], "rows": [], "decision": "NOT_READY"}, status=503)
    universe = {}
    for row in source["rows"]:
        item = universe.setdefault(row["underlying_code"], {"code": row["underlying_code"], "symbol": row["underlying"], "count": 0})
        item["count"] += 1
    rows = [{**r, "quality": assess(r, status)} for r in source["rows"] if r["underlying_code"] in selected and (kind == "both" or r["option_type"] == kind)]
    return JsonResponse({
        **{k: v for k, v in source.items() if k != "rows"},
        "status": status, "decision": "NOT_READY", "chain_status": "SOURCE_REPORTED",
        "universe": sorted(universe.values(), key=lambda x: (x["symbol"], x["code"])),
        "contract_count": len(source["rows"]),
        "rows": sorted(rows, key=lambda x: (x["underlying"], x["expiry_raw"] or "", x["symbol"])),
        "price_unit": "unverified_native_quote",
    })


@require_GET
@never_cache
def collector_health(request):
    return JsonResponse(health())
