"""Research features from a single as-of snapshot of completed trading sessions."""

from __future__ import annotations

from decimal import Decimal
from statistics import mean, pstdev

FEATURE_PERIODS = {
    "ema20_distance": 20,
    "atr14_fraction": 15,
    "rsi14": 15,
    "macd_histogram_fraction": 34,
    "adx14": 28,
    "bollinger20_position": 20,
}


def continuous_suffix(bars: list[dict]) -> list[dict]:
    """Stop at a missing or incompatible previous-close reference."""
    for index in range(len(bars) - 1, 0, -1):
        reference = bars[index].get("previous_close_reference")
        if reference is None or Decimal(reference) != Decimal(bars[index - 1]["close"]):
            return bars[index:]
    return bars


def _smooth(values: list[float], period: int, alpha: float) -> list[float]:
    if len(values) < period:
        return []
    result = [mean(values[:period])]
    for value in values[period:]:
        result.append(result[-1] + alpha * (value - result[-1]))
    return result


def technical_features(window: list[dict]) -> dict[str, float | None]:
    """Indicators on a reference-continuous suffix; never fill a missing value."""
    result = dict.fromkeys(FEATURE_PERIODS)
    if not window:
        return result

    closes = [float(row["close"]) for row in window]
    last = closes[-1]
    ema20 = _smooth(closes, 20, 2 / 21)
    if ema20:
        result["ema20_distance"] = last / ema20[-1] - 1
        center = mean(closes[-20:])
        band = 2 * pstdev(closes[-20:])
        if band:
            result["bollinger20_position"] = (last - (center - band)) / (2 * band)

    if len(closes) >= 34:
        short = _smooth(closes, 12, 2 / 13)
        long = _smooth(closes, 26, 2 / 27)
        macd = [fast - slow for fast, slow in zip(short[14:], long, strict=True)]
        signal = _smooth(macd, 9, 2 / 10)
        result["macd_histogram_fraction"] = (macd[-1] - signal[-1]) / last

    if len(closes) < 15:
        return result
    changes = [right - left for left, right in zip(closes, closes[1:])]
    gain = _smooth([max(change, 0) for change in changes], 14, 1 / 14)[-1]
    loss = _smooth([max(-change, 0) for change in changes], 14, 1 / 14)[-1]
    if gain + loss:
        result["rsi14"] = 100 * gain / (gain + loss)

    highs = [float(row["high"]) for row in window]
    lows = [float(row["low"]) for row in window]
    true_ranges = []
    positive_moves = []
    negative_moves = []
    for index in range(1, len(window)):
        true_ranges.append(max(highs[index], closes[index - 1]) - min(lows[index], closes[index - 1]))
        up = highs[index] - highs[index - 1]
        down = lows[index - 1] - lows[index]
        positive_moves.append(up if up > down and up > 0 else 0)
        negative_moves.append(down if down > up and down > 0 else 0)
    atr = _smooth(true_ranges, 14, 1 / 14)
    result["atr14_fraction"] = atr[-1] / last
    positive = _smooth(positive_moves, 14, 1 / 14)
    negative = _smooth(negative_moves, 14, 1 / 14)
    dx = [100 * abs(up - down) / (up + down) if up + down else 0
          for up, down in zip(positive, negative, strict=True)]
    adx = _smooth(dx, 14, 1 / 14)
    if adx:
        result["adx14"] = adx[-1]
    return result


def describe_coverage(bars: list[dict]) -> dict:
    suffix = continuous_suffix(bars)
    features = technical_features(suffix)
    return {
        "timeframe": "D1",
        "accepted_sessions": len(bars),
        "reference_continuous_sessions": len(suffix),
        "first_session": bars[0]["session_date"] if bars else None,
        "last_session": bars[-1]["session_date"] if bars else None,
        "features": features,
        "feature_status": {
            name: "AVAILABLE" if value is not None else "INSUFFICIENT_DATA"
            for name, value in features.items()
        },
        "session_calendar": "UNVERIFIED",
    }
