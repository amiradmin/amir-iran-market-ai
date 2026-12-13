"""Deterministic observations for manual investigation."""

from __future__ import annotations

from decimal import Decimal
from statistics import mean

from backend.quantitative import relative_trading_volume

VOLUME_LOOKBACK = 5


def summarize_history(bars: list[dict]) -> dict:
    if not bars:
        return {"observation_status": "INSUFFICIENT_DATA"}

    latest = bars[-1]
    prior = bars[-(VOLUME_LOOKBACK + 1):-1]
    relative_volume = None
    if len(prior) == VOLUME_LOOKBACK:
        relative_volume = relative_trading_volume(latest["volume"], mean(row["volume"] for row in prior))

    close_change = None
    prior_close = bars[-2]["close"] if len(bars) >= 2 else None
    reported_reference = latest.get("previous_close_reference")
    if prior_close is not None and reported_reference is not None:
        previous = Decimal(prior_close)
        if Decimal(reported_reference) == previous:
            close_change = float((Decimal(latest["close"]) - previous) / previous)

    return {
        "observation_status": (
            "AVAILABLE" if close_change is not None and relative_volume is not None else "INSUFFICIENT_DATA"
        ),
        "session_date": latest["session_date"],
        "previous_session_date": bars[-2]["session_date"] if prior_close is not None else None,
        "source_time": latest["source_time"],
        "relative_volume": relative_volume,
        "volume_lookback": len(prior),
        "close_change": close_change,
        "investigate_activity": relative_volume is not None and relative_volume > 1,
    }
