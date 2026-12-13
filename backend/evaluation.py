"""Chronological reporting for closed, prospectively recorded paper exercises."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from statistics import mean


@dataclass(frozen=True)
class PaperOutcome:
    source_known_at: datetime
    signal_created_at: datetime
    entry_at: datetime
    closed_at: datetime
    outcome_known_at: datetime
    net_irr: Decimal
    costs_irr: Decimal
    initial_cost_irr: Decimal


def chronological_report(rows: list[PaperOutcome], split: datetime, through: datetime) -> dict:
    if split.tzinfo is None or through.tzinfo is None or split >= through:
        raise ValueError("Provide UTC cutoffs with the split earlier than the evaluation cutoff")

    train, test = [], []
    for row in rows:
        if not (
            row.source_known_at <= row.signal_created_at < row.entry_at <= row.closed_at <= row.outcome_known_at <= through
        ) or row.initial_cost_irr <= 0 or row.costs_irr < 0:
            continue
        if row.signal_created_at < split and row.outcome_known_at < split:
            train.append(row)
        elif row.signal_created_at >= split:
            test.append(row)

    def metrics(observations: list[PaperOutcome]) -> dict:
        return {
            "closed_exercises": len(observations),
            "net_irr": str(sum(row.net_irr for row in observations)) if observations else None,
            "transaction_costs_irr": str(sum(row.costs_irr for row in observations)) if observations else None,
            "mean_net_return": str(mean(row.net_irr / row.initial_cost_irr for row in observations)) if observations else None,
        }

    return {
        "status": "RESEARCH_ONLY" if train and test else "INSUFFICIENT_DATA",
        "execution_assumption": "MANUAL_PAPER_FILL",
        "authorizes_actionable_signals": False,
        "train": metrics(train),
        "out_of_sample": metrics(test),
    }
