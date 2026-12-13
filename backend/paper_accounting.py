"""Accounting for manually entered paper fills, with no executable-price inference."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

CENT = Decimal(".01")


@dataclass(frozen=True)
class Fill:
    request_id: UUID
    side: str
    requested_quantity: int
    filled_quantity: int
    unit_price_irr: Decimal | None
    fees_irr: Decimal
    signal_id: int | None
    exit_reason: str

    @classmethod
    def from_payload(cls, payload: dict) -> Fill:
        side = payload["side"]
        requested = payload["requested_quantity"]
        filled = payload["filled_quantity"]
        if side not in ("BUY", "SELL") or type(requested) is not int or type(filled) is not int:
            raise ValueError("Invalid side or quantity")
        if not 0 <= filled <= requested <= 10**9 or not requested:
            raise ValueError("Invalid requested or filled quantity")
        fees = _amount(payload["fees_irr"], allow_zero=True)
        price = payload.get("unit_price_irr")
        if filled:
            price = _amount(price, allow_zero=False)
        elif price not in (None, "") or fees != 0:
            raise ValueError("A failed fill has no price or fees")
        else:
            price = None
        signal_id = payload.get("signal_id")
        if signal_id is not None and (type(signal_id) is not int or not 1 <= signal_id <= 2**63 - 1):
            raise ValueError("Invalid signal reference")
        reason = payload.get("exit_reason", "CLOSED")
        if reason not in ("CLOSED", "TARGET_REACHED", "STOP_REACHED"):
            raise ValueError("Invalid exit reason")
        return cls(UUID(payload["request_id"]), side, requested, filled, price, fees, signal_id, reason)


def _amount(raw: str, *, allow_zero: bool) -> Decimal:
    if not isinstance(raw, str) or not raw or len(raw) > 20:
        raise ValueError("IRR amounts must be decimal strings")
    value = Decimal(raw)
    if not value.is_finite() or not 0 <= value <= 10**12 or value.as_tuple().exponent < -2:
        raise ValueError("Invalid IRR amount")
    if not allow_zero and value == 0:
        raise ValueError("Fill price must be positive")
    return value


def apply_fill(fill: Fill, quantity: int, cost: Decimal) -> tuple[int, Decimal, Decimal | None]:
    if not fill.filled_quantity:
        return quantity, cost, None
    assert fill.unit_price_irr is not None
    gross = fill.unit_price_irr * fill.filled_quantity
    if fill.side == "BUY":
        return quantity + fill.filled_quantity, cost + gross + fill.fees_irr, None
    if fill.filled_quantity > quantity:
        raise ValueError("Paper position does not hold that quantity")
    remaining = quantity - fill.filled_quantity
    allocated = (cost * fill.filled_quantity / quantity).quantize(CENT) if remaining else cost
    return remaining, cost - allocated, gross - fill.fees_irr - allocated
