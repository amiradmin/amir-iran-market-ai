"""Lifecycle transitions are separate from signal creation and paper accounting."""

from __future__ import annotations

TRANSITIONS = {
    "CREATED": {"WAITING_CONFIRMATION", "INVALIDATED", "EXPIRED"},
    "WAITING_CONFIRMATION": {"ACTIVE", "INVALIDATED", "EXPIRED"},
    "ACTIVE": {"INVALIDATED", "EXPIRED", "TARGET_REACHED", "STOP_REACHED", "CLOSED"},
}


def check_transition(current: str, next_state: str) -> None:
    if next_state not in TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid signal transition {current} to {next_state}")
