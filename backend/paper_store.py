from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from backend.decision_store import advance
from backend.models import PaperFill, PaperPortfolio, SignalOutcome, TradingSignal
from backend.paper_accounting import Fill, apply_fill


@transaction.atomic
def record_fill(symbol: str, ins_code: str, data: Fill) -> tuple[PaperFill, bool]:
    portfolio, _ = PaperPortfolio.objects.get_or_create(pk=1)
    PaperPortfolio.objects.select_for_update().get(pk=portfolio.pk)
    existing = PaperFill.objects.filter(request_id=data.request_id).first()
    if existing is not None:
        if (
            existing.ins_code, existing.side, existing.requested_quantity, existing.filled_quantity,
            existing.unit_price_irr, existing.fees_irr, existing.signal_id, existing.exit_reason,
        ) != (
            ins_code, data.side, data.requested_quantity, data.filled_quantity,
            data.unit_price_irr, data.fees_irr, data.signal_id, data.exit_reason,
        ):
            raise ValueError("This request ID already belongs to a different fill")
        return existing, False

    previous = PaperFill.objects.filter(portfolio=portfolio, ins_code=ins_code, filled_quantity__gt=0).order_by("-id").first()
    quantity = previous.remaining_quantity if previous else 0
    cost = previous.remaining_cost_irr if previous else Decimal(0)
    if quantity and previous.signal_id != data.signal_id and data.filled_quantity:
        raise ValueError("Close the existing position before changing its signal link")

    signal = None
    if data.signal_id is not None:
        signal = TradingSignal.objects.select_for_update().filter(pk=data.signal_id, ins_code=ins_code).first()
        if signal is None or signal.state not in ("WAITING_CONFIRMATION", "ACTIVE"):
            raise ValueError("That research signal is not available for paper exercise")

    remaining, basis, realized = apply_fill(data, quantity, cost)
    if data.exit_reason != "CLOSED":
        if not signal or data.side != "SELL" or not data.filled_quantity or remaining:
            raise ValueError("A target or stop outcome requires a complete linked paper exit")
        _check_price_condition(data, signal.plan)

    fill = PaperFill.objects.create(
        portfolio=portfolio, signal=signal, request_id=data.request_id, symbol=symbol, ins_code=ins_code,
        side=data.side, requested_quantity=data.requested_quantity, filled_quantity=data.filled_quantity,
        unit_price_irr=data.unit_price_irr, fees_irr=data.fees_irr, remaining_quantity=remaining,
        remaining_cost_irr=basis, realized_net_irr=realized, exit_reason=data.exit_reason,
    )
    if signal and data.filled_quantity:
        if signal.state == "WAITING_CONFIRMATION":
            advance(signal, "ACTIVE", "manual_paper_fill")
        if not remaining:
            _close_exercise(signal, fill, data.exit_reason)
    return fill, True


def _check_price_condition(data: Fill, plan: dict) -> None:
    if plan.get("price_unit") != "IRR" or data.unit_price_irr is None:
        raise ValueError("Signal has no verified IRR exit threshold")
    if data.exit_reason == "STOP_REACHED":
        stop = plan.get("stop_loss")
        if stop is not None and data.unit_price_irr <= Decimal(stop):
            return
    else:
        targets = plan.get("take_profit_targets") or []
        if targets and data.unit_price_irr >= min(map(Decimal, targets)):
            return
    raise ValueError("Reported fill price does not meet the signal threshold")


def _close_exercise(signal: TradingSignal, fill: PaperFill, reason: str) -> None:
    fills = list(signal.fills.filter(filled_quantity__gt=0))
    opening_cost = sum((x.filled_quantity * x.unit_price_irr + x.fees_irr for x in fills if x.side == "BUY"), Decimal(0))
    proceeds = sum((x.filled_quantity * x.unit_price_irr - x.fees_irr for x in fills if x.side == "SELL"), Decimal(0))
    SignalOutcome.objects.create(
        signal=signal, closed_at=fill.recorded_at, net_irr=proceeds - opening_cost, cost_irr=opening_cost,
        fees_irr=sum((x.fees_irr for x in fills), Decimal(0)), execution_assumption="MANUAL_PAPER_FILL",
    )
    advance(signal, reason, "manual_paper_exit")
