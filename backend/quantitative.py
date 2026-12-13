"""Pure indicators. Returns and deviations are fractions, and money flow is in IRR."""

from __future__ import annotations

from fractions import Fraction
from math import isfinite

Number = int | float
Input = Number | None


def _values(**inputs: Input) -> dict[str, Number] | None:
    values: dict[str, Number] = {}
    for name, value in inputs.items():
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a nonnegative finite number or None")
        try:
            valid = isfinite(value) and value >= 0
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError(f"{name} must be a nonnegative finite number or None")
        values[name] = value
    return values if len(values) == len(inputs) else None


def _result(value: float) -> float:
    if not isfinite(value):
        raise ValueError("Indicator result exceeds the supported numeric range")
    return value


def relative_trading_volume(volume: Input, historical_mean_volume: Input) -> float | None:
    """Divide observed volume by the mean from prior comparable periods."""
    values = _values(volume=volume, historical_mean_volume=historical_mean_volume)
    if values is None or values["historical_mean_volume"] == 0:
        return None
    return _result(values["volume"] / values["historical_mean_volume"])


def last_price_deviation(last_price_irr: Input, closing_price_irr: Input) -> float | None:
    """Return (last price - closing price) / closing price in the same IRR units."""
    values = _values(last_price_irr=last_price_irr, closing_price_irr=closing_price_irr)
    if values is None or values["closing_price_irr"] == 0:
        return None
    return _result((values["last_price_irr"] - values["closing_price_irr"]) / values["closing_price_irr"])


def individual_buyer_seller_power(
    buy_volume: Input, buyer_count: Input, sell_volume: Input, seller_count: Input
) -> float | None:
    """Divide individual volume per buyer by individual volume per seller."""
    values = _values(
        buy_volume=buy_volume, buyer_count=buyer_count,
        sell_volume=sell_volume, seller_count=seller_count,
    )
    for count in (buyer_count, seller_count):
        if count is not None and count % 1:
            raise ValueError("Participant counts must be whole numbers")
    if values is None or 0 in (values["buyer_count"], values["seller_count"], values["sell_volume"]):
        return None
    try:
        # Exact integer ratios avoid overflow or underflow in the intermediate averages.
        ratio = (
            Fraction(values["buy_volume"]) * Fraction(values["seller_count"])
            / (Fraction(values["buyer_count"]) * Fraction(values["sell_volume"]))
        )
        return float(ratio)
    except OverflowError as error:
        raise ValueError("Indicator result exceeds the supported numeric range") from error


def net_individual_money_flow(buy_value_irr: Input, sell_value_irr: Input) -> Number | None:
    """Subtract individual traded sell value from traded buy value, in IRR."""
    values = _values(buy_value_irr=buy_value_irr, sell_value_irr=sell_value_irr)
    if values is None:
        return None
    return values["buy_value_irr"] - values["sell_value_irr"]


def domestic_gold_return_baseline(current_irr_per_unit: Input, prior_irr_per_unit: Input) -> float | None:
    """Return the simple price change for a consistent domestic gold series."""
    values = _values(current_irr_per_unit=current_irr_per_unit, prior_irr_per_unit=prior_irr_per_unit)
    if values is None or values["prior_irr_per_unit"] == 0:
        return None
    return _result(
        (values["current_irr_per_unit"] - values["prior_irr_per_unit"]) / values["prior_irr_per_unit"]
    )
