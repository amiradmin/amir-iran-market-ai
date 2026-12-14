from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import RequestDataTooBig
from django.db.models import Count, Sum
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from backend.decision_store import current_positions, ranked_watchlist, scan_watchlist
from backend.instruments import instrument_reference, watchlist_symbols
from backend.models import DailyHistorySnapshot, FundNavObservation, PaperFill, SignalOutcome, TradingSignal
from backend.paper_accounting import Fill
from backend.paper_store import record_fill
from backend.swing_features import describe_coverage
from backend.fund_intelligence import fund_research


@require_GET
@never_cache
def recommendations(request: HttpRequest) -> JsonResponse:
    trading_mode = request.GET.get("trading_mode", "SWING")
    if trading_mode not in ("SWING", "INTRADAY"):
        return JsonResponse({"error": "INVALID_TRADING_MODE"}, status=400)

    as_of = timezone.now()
    references = instrument_reference()
    if trading_mode == "SWING":
        rows, snapshots = scan_watchlist(as_of)
        nav_codes = [item["ins_code"] for item in references.values() if item.get("volume_unit") == "fund_units"]
        nav_rows = {item.ins_code: item for item in FundNavObservation.objects.filter(
            ins_code__in=nav_codes, retrieved_at__lte=as_of
        ).order_by("ins_code", "-session_date", "-source_clock", "-retrieved_at", "-pk").distinct("ins_code")}
        for row in rows:
            snapshot = snapshots.get(references.get(row["symbol"], {}).get("ins_code"))
            row["coverage"] = describe_coverage(snapshot.bars if snapshot else [])
            row["coverage"]["source_url"] = snapshot.source_url if snapshot else None
            row["fund_research"] = fund_research(row["symbol"], references.get(row["symbol"], {}), row["coverage"])
            nav = nav_rows.get(references.get(row["symbol"], {}).get("ins_code"))
            if row["fund_research"] is not None:
                row["fund_research"]["provider_nav"] = {
                    "redemption": nav.redemption, "subscription": nav.subscription,
                    "subscription_difference": float(Decimal(nav.subscription) / Decimal(nav.redemption) - 1),
                    "session_date": nav.session_date.isoformat(), "source_clock": nav.source_clock,
                    "retrieved_at_utc": nav.retrieved_at.isoformat(), "source_url": nav.source_url,
                    "status": "OBSERVED_UNVERIFIED", "price_unit": "UNVERIFIED_NATIVE_QUOTE",
                } if nav else None
        has_daily_history = any(row["coverage"]["accepted_sessions"] for row in rows)
        ranked = ranked_watchlist(rows)
    else:
        symbols = watchlist_symbols()
        quantities = {fill.ins_code: fill.remaining_quantity for fill in current_positions(as_of)}
        rows = [{
            "symbol": symbol, "classification": references.get(symbol, {}).get("classification"),
            "paper_quantity": quantities.get(references.get(symbol, {}).get("ins_code"), 0),
            "status": "INSUFFICIENT_DATA",
        } for symbol in symbols]
        has_daily_history = DailyHistorySnapshot.objects.filter(
            ins_code__in=[references[symbol]["ins_code"] for symbol in symbols if symbol in references],
            retrieved_at__lte=as_of,
        ).exclude(bars=[]).exists()
        ranked = []

    modes = {
        "SWING": {
            "timeframes": ["D1"], "target_sessions": [1, 5], "extended_sessions": [5, 10],
            "data_status": "AVAILABLE" if has_daily_history else "INSUFFICIENT_DATA",
            "blockers": ["unverified_execution", "unvalidated_strategy"], "readiness": "NOT_READY",
        },
        "INTRADAY": {
            "timeframes": ["M1", "M5", "M15", "M30", "H1"], "target_sessions": None,
            "extended_sessions": None, "data_status": "INSUFFICIENT_DATA", "readiness": "NOT_READY",
            "blockers": ["unverified_intraday_bars", "unverified_session_calendar", "unverified_execution"],
        },
    }
    return JsonResponse({
        "as_of_utc": as_of.isoformat(), "mode": "PAPER_ONLY", "trading_mode": trading_mode,
        "trading_modes": modes, "readiness": "NOT_READY",
        "historical_evaluation": "INSUFFICIENT_DATA", "strategy_validation": "EXPERIMENTAL",
        "opportunity_score": {"status": "NOT_READY", "value": None},
        "entry_readiness": {"status": "NOT_READY"},
        "market_regime": "UNKNOWN", "model_readiness": "NOT_READY",
        "ranked_eligible_symbols": ranked, "symbols": rows,
    })


@require_GET
@never_cache
def signal_history(request: HttpRequest) -> JsonResponse:
    signals = TradingSignal.objects.select_related("outcome").prefetch_related("events").order_by("-created_at", "-pk")[:50]
    paper_summaries = SignalOutcome.objects.filter(execution_assumption="MANUAL_PAPER_FILL").values(
        "signal__strategy", "signal__version",
    ).annotate(exercises=Count("id"), net_irr=Sum("net_irr"), fees_irr=Sum("fees_irr")).order_by(
        "signal__strategy", "signal__version",
    )
    return JsonResponse({"signals": [
        {
            "id": item.pk, "symbol": item.symbol, "strategy": item.strategy, "version": item.version,
            "session_date": item.session_date, "created_at": item.created_at, "action": item.action,
            "state": item.state, "mode": "EXPERIMENTAL",
            "events": [
                {"state": event.state, "recorded_at": event.recorded_at, "reason": event.reason}
                for event in sorted(item.events.all(), key=lambda event: event.pk)
            ],
            "outcome": (
                {"net_irr": item.outcome.net_irr, "fees_irr": item.outcome.fees_irr,
                 "closed_at": item.outcome.closed_at, "execution_assumption": item.outcome.execution_assumption}
                if hasattr(item, "outcome") else None
            ),
        }
        for item in signals
    ], "paper_summaries": [
        {"strategy": row["signal__strategy"], "version": row["signal__version"], "exercises": row["exercises"],
         "net_irr": row["net_irr"], "fees_irr": row["fees_irr"]}
        for row in paper_summaries
    ]})


def _fill_record(fill: PaperFill) -> dict:
    return {
        "request_id": fill.request_id, "symbol": fill.symbol, "side": fill.side,
        "signal_id": fill.signal_id, "requested_quantity": fill.requested_quantity,
        "filled_quantity": fill.filled_quantity, "unit_price_irr": fill.unit_price_irr,
        "fees_irr": fill.fees_irr, "realized_net_irr": fill.realized_net_irr,
        "recorded_at": fill.recorded_at, "execution": fill.execution,
    }


@require_http_methods(["GET", "POST"])
@ensure_csrf_cookie
@never_cache
def paper_portfolio(request: HttpRequest) -> JsonResponse:
    if request.method == "POST":
        return _post_fill(request)

    positions = [item for item in current_positions() if item.remaining_quantity]
    total_basis = sum((item.remaining_cost_irr for item in positions), Decimal(0))
    recent = PaperFill.objects.filter(portfolio_id=1).order_by("-id")[:50]
    realized = PaperFill.objects.filter(portfolio_id=1).aggregate(total=Sum("realized_net_irr"))["total"]
    return JsonResponse({
        "mode": "PAPER_ONLY",
        "realized_net_irr": realized,
        "positions": [
            {"symbol": item.symbol, "quantity": item.remaining_quantity,
             "cost_basis_irr": item.remaining_cost_irr, "signal_id": item.signal_id,
             "cost_basis_share": item.remaining_cost_irr / total_basis if total_basis else None}
            for item in positions
        ],
        "fills": [_fill_record(item) for item in recent],
    })


def _post_fill(request: HttpRequest) -> JsonResponse:
    if request.content_type != "application/json":
        return JsonResponse({"error": "INVALID_PAPER_FILL"}, status=415)
    try:
        if len(request.body) > 4096:
            raise ValueError("Paper fill too large")
        payload = json.loads(request.body)
        if not isinstance(payload, dict) or not isinstance(payload.get("symbol"), str):
            raise ValueError("Missing symbol")
        symbol = payload["symbol"]
        instrument = instrument_reference().get(symbol)
        if instrument is None or symbol not in watchlist_symbols():
            raise ValueError("Symbol not configured for the paper portfolio")
        data = Fill.from_payload(payload)
        fill, created = record_fill(symbol, instrument["ins_code"], data)
    except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation, RequestDataTooBig):
        return JsonResponse({"error": "INVALID_PAPER_FILL"}, status=400)
    return JsonResponse(_fill_record(fill), status=201 if created else 200)


@require_GET
@never_cache
def market_scanner(request: HttpRequest) -> JsonResponse:
    from backend.market_scanner import scan_market
    from backend.market_watch import market_snapshot

    query = request.GET.get("q", "")
    status = request.GET.get("status", "")
    try:
        page = int(request.GET.get("page", "1"))
    except ValueError:
        return JsonResponse({"error": "INVALID_SCANNER_FILTER"}, status=400)
    if len(query) > 100 or not 1 <= page <= 10000 or status not in (
        "", "BUY", "WATCH", "WAIT", "INSUFFICIENT_DATA", "AVOID",
    ):
        return JsonResponse({"error": "INVALID_SCANNER_FILTER"}, status=400)
    snapshot, market_status = market_snapshot()
    if snapshot is None:
        return JsonResponse({"market_status": market_status, "readiness": "INSUFFICIENT_DATA"}, status=503)
    return JsonResponse(scan_market(snapshot, market_status, timezone.now(), query, status, page))
