"""Versioned research hypotheses. Thresholds define rules, not trading advice."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import mean, stdev
from typing import Callable

from backend.intelligence import summarize_history

RULE_VERSION = "1.3.0"
TREND_WINDOW = 21
EQUITY_LIKE = frozenset({"equity", "equity_fund", "leveraged_fund"})
ALL_TYPES = EQUITY_LIKE | {"gold_fund", "fixed_income_fund"}

# Disabled until independently verified, timestamped adapters are available.
EXTERNAL_INPUTS = (
    "buyer_seller_power", "individual_money_flow", "market_regime", "nav_premium",
    "global_gold", "exchange_rates", "news_sentiment", "forecast",
)
EXECUTION_INPUTS = (
    "price_currency", "transaction_costs", "bid_ask_spread", "executable_liquidity",
    "price_limits", "order_queues", "suspensions", "market_session", "portfolio_exposure",
    "partial_fill_assumptions",
)


@dataclass(frozen=True)
class Strategy:
    key: str
    instruments: frozenset[str]
    required: tuple[str, ...]
    entry: str
    exit: str
    invalidation: str
    detect: Callable[[dict], bool]
    validation: str = "EXPERIMENTAL"


ENTRY_CHECKS = {
    "trend_pullback": (
        ("rising_trend", ("trend",), lambda f: f["trend"] > 0),
        ("pullback_below_average", ("pullback",), lambda f: f["pullback"] < 0),
        ("positive_close_change", ("momentum",), lambda f: f["momentum"] > 0),
    ),
    "breakout_confirmation": (
        ("above_resistance", ("close", "resistance"), lambda f: f["close"] > f["resistance"]),
        ("above_average_volume", ("relative_volume",), lambda f: f["relative_volume"] > 1),
    ),
    "mean_reversion": (
        ("pullback_beyond_volatility", ("pullback", "volatility"), lambda f: f["pullback"] < -f["volatility"]),
        ("positive_close_change", ("momentum",), lambda f: f["momentum"] > 0),
    ),
    "gold_fund_valuation": (
        ("nav_discount", ("nav_premium",), lambda f: f["nav_premium"] < 0),
        ("gold_fx_alignment", ("gold_fx_confirmation",), lambda f: f["gold_fx_confirmation"] is True),
    ),
    "volume_confirmation": (
        ("above_average_volume", ("relative_volume",), lambda f: f["relative_volume"] > 1),
    ),
}


def entry_diagnostics(classification: str | None, facts: dict) -> list[dict]:
    result = []
    for strategy in STRATEGIES:
        if classification not in strategy.instruments or strategy.key not in ENTRY_CHECKS:
            continue
        conditions = []
        for code, inputs, predicate in ENTRY_CHECKS[strategy.key]:
            if any(facts.get(key) is None for key in inputs):
                outcome = "INSUFFICIENT_DATA"
            else:
                outcome = "MET" if predicate(facts) else "NOT_MET"
            conditions.append({"condition": code, "status": outcome})
        result.append({"strategy": strategy.key, "conditions": conditions})
    return result


def _entry_matches(key: str, facts: dict) -> bool:
    return all(predicate(facts) for _, _, predicate in ENTRY_CHECKS[key])


def trend_pullback(facts: dict) -> bool:
    return _entry_matches("trend_pullback", facts)


def breakout_confirmation(facts: dict) -> bool:
    return _entry_matches("breakout_confirmation", facts)


def mean_reversion(facts: dict) -> bool:
    return _entry_matches("mean_reversion", facts)


def gold_fund_valuation(facts: dict) -> bool:
    return _entry_matches("gold_fund_valuation", facts)


def volume_confirmation(facts: dict) -> bool:
    return _entry_matches("volume_confirmation", facts)


def risk_based_exit(facts: dict) -> bool:
    return facts["paper_quantity"] > 0 and facts["executable_bid"] <= facts["position_stop"]


STRATEGIES = (
    Strategy("trend_pullback", EQUITY_LIKE, ("trend", "pullback", "momentum"),
             "rising_trend_pullback_rebound", "trend_break_or_plan_exit", "trend_lost", trend_pullback),
    Strategy("breakout_confirmation", EQUITY_LIKE, ("close", "resistance", "relative_volume"),
             "close_above_resistance_with_volume", "failed_breakout_or_plan_exit", "back_below_resistance",
             breakout_confirmation),
    Strategy("mean_reversion", frozenset({"equity", "equity_fund"}), ("pullback", "volatility", "momentum"),
             "below_mean_volatility_rebound", "mean_recovered_or_plan_exit", "new_downside_break",
             mean_reversion),
    Strategy("gold_fund_valuation", frozenset({"gold_fund"}), ("nav_premium", "gold_fx_confirmation"),
             "discount_confirmed_by_gold_and_fx", "discount_closes_or_plan_exit", "stale_nav_or_failed_confirmation",
             gold_fund_valuation),
    Strategy("volume_confirmation", ALL_TYPES, ("relative_volume",),
             "above_prior_five_session_average", "requires_independent_exit_rule", "volume_confirmation_lost",
             volume_confirmation),
    Strategy("risk_based_exit", ALL_TYPES, ("paper_quantity", "executable_bid", "position_stop"),
             "requires_existing_position", "bid_reaches_position_stop", "missing_book_or_position",
             risk_based_exit, "DISABLED_MISSING_INPUTS"),
)


def feature_inputs(bars: list[dict], quantity: int) -> dict:
    observation = summarize_history(bars)
    facts = {
        "relative_volume": observation.get("relative_volume"),
        "momentum": observation.get("close_change"),
        "paper_quantity": quantity,
    }
    if len(bars) < TREND_WINDOW:
        return facts

    window = bars[-TREND_WINDOW:]
    closes = [Decimal(row["close"]) for row in window]
    # Freeze all price-window features when the provider's previous-close references break continuity.
    for index, row in enumerate(window[1:]):
        reference = row.get("previous_close_reference")
        if reference is None or Decimal(reference) != closes[index]:
            return facts

    prior_average = mean(closes[:-1])
    daily_changes = [float((right - left) / left) for left, right in zip(closes, closes[1:])]
    return {
        **facts,
        "close": closes[-1],
        "trend": float(mean(closes[-6:-1]) / prior_average - 1),
        "pullback": float(closes[-1] / prior_average - 1),
        "volatility": stdev(daily_changes[:-1]),
        "support": min(Decimal(row["low"]) for row in window[:-1]),
        "resistance": max(Decimal(row["high"]) for row in window[:-1]),
    }


def assess_strategy(strategy: Strategy, classification: str | None, facts: dict) -> dict:
    missing = [key for key in strategy.required if facts.get(key) is None]
    if classification not in strategy.instruments:
        status = "NOT_APPLICABLE"
    elif missing:
        status = "INSUFFICIENT_DATA"
    elif strategy.detect(facts):
        status = "DETECTED"
    else:
        status = "NOT_DETECTED"
    return {
        "strategy": strategy.key,
        "version": RULE_VERSION,
        "validation": strategy.validation,
        "status": status,
        "required_inputs": strategy.required,
        "missing_inputs": missing,
        "entry_condition": strategy.entry,
        "exit_condition": strategy.exit,
        "invalidation": strategy.invalidation,
    }
