"""Decision stages and transparent eligibility rules for a manual trading plan."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from backend.strategies import EXECUTION_INPUTS, EXTERNAL_INPUTS, STRATEGIES, assess_strategy, entry_diagnostics, feature_inputs


TYPE_INPUTS = {
    "equity": ("corporate_actions", "equity_benchmark"),
    "equity_fund": ("nav_premium", "equity_benchmark"),
    "leveraged_fund": ("nav_premium", "leverage_terms", "equity_benchmark"),
    "gold_fund": ("nav_premium", "global_gold", "exchange_rates"),
    "fixed_income_fund": ("nav_premium", "distributions", "yield_context"),
}


@dataclass(frozen=True)
class ExecutionEvidence:
    source_is_current: bool = False
    strategy_validated: bool = False
    usable_plan: bool = False
    restrictions_checked: bool = False
    restricted: bool = False


def choose_action(
    *, has_data: bool, owns_position: bool | None, opportunity: bool, entry_confirmed: bool,
    exit_confirmed: bool, execution: ExecutionEvidence,
) -> str:
    if execution.restrictions_checked and execution.restricted and owns_position is False:
        return "AVOID"
    if not has_data:
        return "INSUFFICIENT_DATA"
    ready = (
        execution.source_is_current and execution.strategy_validated and execution.usable_plan
        and execution.restrictions_checked and not execution.restricted
    )
    if owns_position is True:
        if not ready:
            return "WAIT"
        return "SELL" if exit_confirmed else "HOLD"
    if owns_position is None:
        return "WAIT"
    if opportunity and ready and entry_confirmed:
        return "BUY"
    return "WATCH" if opportunity else "WAIT"


def rank_eligible(opportunities: list[dict]) -> list[dict]:
    """Order fully eligible plans by out-of-sample quality, liquidity, risk and net reward."""
    required = ("validated_net_return", "executable_liquidity", "potential_risk_irr", "expected_net_reward_irr")
    eligible = [
        row for row in opportunities
        if row.get("status") == "BUY" and all(
            isinstance(row.get(key), Decimal) and row[key].is_finite() for key in required
        ) and row["executable_liquidity"] > 0 and row["potential_risk_irr"] > 0
        and row["expected_net_reward_irr"] > 0
    ]
    return sorted(eligible, key=lambda row: (
        -row["validated_net_return"], -row["executable_liquidity"],
        row["potential_risk_irr"], -row["expected_net_reward_irr"], row["symbol"],
    ))


def scan_instrument(
    symbol: str, instrument: dict, bars: list[dict], quantity: int,
    retrieved_at: datetime | None, as_of: datetime,
) -> dict:
    classification = instrument.get("classification")
    instrument_type = classification["type"] if classification else None
    facts = feature_inputs(bars, quantity)
    assessments = [assess_strategy(strategy, instrument_type, facts) for strategy in STRATEGIES]
    supporting = [row["strategy"] for row in assessments if row["status"] == "DETECTED"]
    contradicting = [row["strategy"] for row in assessments if row["status"] == "NOT_DETECTED"]
    if facts.get("momentum") is not None and facts["momentum"] <= 0:
        contradicting.append("close_not_higher")
    has_data = bool(bars and classification and facts.get("relative_volume") is not None)
    status = choose_action(
        has_data=has_data, owns_position=quantity > 0, opportunity=bool(supporting),
        entry_confirmed=False, exit_confirmed=False, execution=ExecutionEvidence(),
    )
    return {
        "symbol": symbol,
        "status": status,
        "classification": classification,
        "paper_quantity": quantity,
        "strategies": assessments,
        "entry_diagnostics": entry_diagnostics(instrument_type, facts),
        "features": {key: facts.get(key) for key in ("relative_volume", "momentum", "trend", "pullback", "volatility")},
        "instrument_requirements": TYPE_INPUTS.get(instrument_type, ()),
        "plan": {
            "signal_created_at": None,
            "data_freshness": {
                "session_date": bars[-1]["session_date"] if bars else None,
                "retrieved_at_utc": retrieved_at.isoformat() if retrieved_at else None,
                "retrieval_age_seconds": max(0, int((as_of - retrieved_at).total_seconds())) if retrieved_at else None,
                "execution_freshness": "UNVERIFIED",
            },
            "trading_horizon": None,
            "entry_price_zone": None,
            "entry_confirmation": [row["entry_condition"] for row in assessments if row["strategy"] in supporting],
            "stop_loss": None,
            "take_profit_targets": None,
            "expected_holding_period": None,
            "potential_reward": None,
            "potential_risk": None,
            "reward_to_risk_ratio": None,
            "signal_expiration": None,
            "invalidation_conditions": [row["invalidation"] for row in assessments if row["strategy"] in supporting],
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "execution_restrictions": EXECUTION_INPUTS,
            "missing_analytical_inputs": EXTERNAL_INPUTS,
        },
        "readiness": "NOT_READY",
    }
