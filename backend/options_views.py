from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.db import DatabaseError
from backend.models import OptionsSnapshot
from backend.options_coverage import audit
from backend.options_feed import code
from backend.options_history import latest, health, processing
from backend.options_quality import assess
from backend.options_quantitative import research_context
from django.utils import timezone

@require_GET
@never_cache
def scan(request):
    selected = set(request.GET.getlist("underlying"))
    scope = request.GET.get("scan_symbols")
    scan_codes = None if scope is None else set(scope.split(","))
    if scan_codes is not None and (len(scan_codes) > 500 or any(not code(i) for i in scan_codes)):
        return JsonResponse({"error": "INVALID_SCAN_SYMBOLS"}, status=400)
    kind = request.GET.get("type", "both")
    if len(selected) > 500 or any(not code(s) for s in selected) or kind not in ("call", "put", "both"):
        return JsonResponse({"error": "INVALID_OPTIONS_FILTER"}, status=400)
    source, status = latest()
    if source is None:
        return JsonResponse({"status": status, "collector": health(), "universe": [], "rows": [], "decision": "NOT_READY"}, status=503)
    universe = {}
    for row in source["rows"]:
        item = universe.setdefault(row["underlying_code"], {"code": row["underlying_code"], "symbol": row["underlying"], "count": 0})
        item["count"] += 1
    rows = [{**r, "quality": assess(r, status)} for r in source["rows"] if r["underlying_code"] in selected and (kind == "both" or r["option_type"] == kind)]
    observations = source.get("underlying_observations", {})
    as_of = timezone.now()
    from functools import lru_cache

    @lru_cache(maxsize=3)
    def lookup(start, end):
        return OptionsSnapshot.objects.filter(
            retrieved_at__gte=start, retrieved_at__lte=end
        ).order_by("-retrieved_at").first()

    try:
        coverage = audit(rows, source, status, as_of, lookup)
    except DatabaseError:
        coverage = {"status": "INSUFFICIENT_DATA", "decision": "NOT_READY", "reason": "HISTORY_ERROR"}
    screen = None
    if request.GET.get("view") == "timing":
        source["processing"] = processing()
        from backend.intraday.scanner import scan_market
        try:
            screen = scan_market(source, status, as_of, lookup, scan_codes)
        except DatabaseError:
            screen = {"status":"INSUFFICIENT_DATA", "reason":"DATABASE_ERROR"}
        from backend.intraday.engine import report
        for row in rows:
            if row["ins_code"] == request.GET.get("contract"):
                from backend.intraday.broker import crosscheck
                row["secondary"] = crosscheck(row)
                try:
                    row["trial"] = report(row)
                except DatabaseError:
                    row["trial"] = None
    else:
        from backend.options_volatility import volatility_by_code
        from backend.options_kalman import kalman_by_code
        volatility = volatility_by_code(set(universe), as_of)
        trends = kalman_by_code(selected.intersection(universe), as_of)
        for key, item in universe.items():
            item["volatility"] = volatility[key]
            item["kalman"] = trends.get(key)
        for row in rows:
            row["quantitative"] = research_context(row, observations)
            row["quantitative"]["historical_volatility"] = volatility[row["underlying_code"]]
    return JsonResponse({
        **{k: v for k, v in source.items() if k not in ("rows", "underlying_observations")},
        "status": status, "decision": "NOT_READY", "chain_status": "SOURCE_REPORTED", "coverage": coverage, "screen": screen,
        "universe": sorted(universe.values(), key=lambda x: (x["symbol"], x["code"])),
        "contract_count": len(source["rows"]),
        "rows": sorted(rows, key=lambda x: (x["underlying"], x["expiry_raw"] or "", x["symbol"])),
        "price_unit": "unverified_native_quote",
    })


@require_GET
@never_cache
def collector_health(request):
    return JsonResponse(health())

@require_GET
@never_cache
def scenario(request):
    from backend.options_quantitative import black_scholes, implied_volatility
    try:
        s,k,t,r,v,q = (float(request.GET[name]) for name in ("spot","strike","years","rate","volatility","dividend"))
        side = request.GET["side"]
        values = black_scholes(s,k,t,r,v,side,q)
        premium = request.GET.get("premium")
        iv = implied_volatility(s,k,t,r,float(premium),side,q) if premium else None
    except (KeyError, ValueError, OverflowError, ZeroDivisionError):
        return JsonResponse({"error":"INVALID_SCENARIO"},status=400)
    ratio = s/k if side == "call" else k/s
    return JsonResponse({"status":"HYPOTHETICAL_SCENARIO","decision":"NOT_READY",
        "moneyness":"ATM" if abs(s-k)/k <= .01 else "ITM" if ratio>1 else "OTM",
        "atm_band_fraction":.01,"values":values,"implied_volatility":iv})


@require_GET
@never_cache
def forecast_status(request):
    from backend.options_forecasts import summary
    identity = request.GET.get("underlying")
    if not code(identity):
        return JsonResponse({"error":"INVALID_UNDERLYING"},status=400)
    return JsonResponse({**summary(identity), 'kronos': summary(identity, 'kronos_mini_calendar_v1')})
