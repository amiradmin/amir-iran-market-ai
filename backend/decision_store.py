from __future__ import annotations

from datetime import datetime

from django.db import transaction

from backend.decision import rank_eligible, scan_instrument
from backend.instruments import instrument_reference, watchlist_symbols
from backend.models import DailyHistorySnapshot, PaperFill, SignalEvent, TradingSignal
from backend.signal_lifecycle import check_transition


def latest_snapshots(codes: list[str], as_of: datetime) -> dict:
    return {
        item.ins_code: item
        for item in DailyHistorySnapshot.objects.filter(ins_code__in=codes, retrieved_at__lte=as_of)
        .order_by("ins_code", "-retrieved_at", "-pk")
        .distinct("ins_code")
    }


def current_positions(as_of: datetime | None = None):
    fills = PaperFill.objects.filter(portfolio_id=1, filled_quantity__gt=0)
    if as_of is not None:
        fills = fills.filter(recorded_at__lte=as_of)
    return fills.order_by("ins_code", "-id").distinct("ins_code")


def scan_watchlist(as_of: datetime) -> tuple[list[dict], dict]:
    symbols = watchlist_symbols()
    instruments = instrument_reference()
    snapshots = latest_snapshots(
        [instruments[symbol]["ins_code"] for symbol in symbols if symbol in instruments], as_of,
    )
    quantities = {fill.ins_code: fill.remaining_quantity for fill in current_positions(as_of)}
    latest_signals = {
        row.ins_code: row
        for row in TradingSignal.objects.filter(ins_code__in=snapshots, created_at__lte=as_of)
        .order_by("ins_code", "-created_at", "-pk")
        .distinct("ins_code")
    }
    findings = []
    for symbol in symbols:
        instrument = instruments.get(symbol, {})
        code = instrument.get("ins_code")
        snapshot = snapshots.get(code)
        row = scan_instrument(
            symbol, instrument, snapshot.bars if snapshot else [], quantities.get(code, 0),
            snapshot.retrieved_at if snapshot else None, as_of,
        )
        signal = latest_signals.get(code)
        if signal and row["plan"]["data_freshness"]["session_date"] == signal.session_date.isoformat():
            row["plan"]["signal_created_at"] = signal.created_at.isoformat()
        findings.append(row)
    return findings, snapshots


def ranked_watchlist(rows: list[dict]) -> list[str]:
    return [row["symbol"] for row in rank_eligible(rows)]


def advance(signal: TradingSignal, state: str, reason: str) -> None:
    check_transition(signal.state, state)
    signal.state = state
    signal.save(update_fields=["state"])
    SignalEvent.objects.create(signal=signal, state=state, reason=reason)


@transaction.atomic
def record_experimental_signals(rows: list[dict], snapshots: dict, instruments: dict) -> int:
    created_count = 0
    for row in rows:
        code = instruments.get(row["symbol"], {}).get("ins_code")
        snapshot = snapshots.get(code)
        if not snapshot or row["status"] == "INSUFFICIENT_DATA":
            continue
        day = row["plan"]["data_freshness"]["session_date"]
        detected = {
            item["strategy"]: item for item in row["strategies"]
            if item["status"] == "DETECTED" and item["validation"] == "EXPERIMENTAL"
        }
        pending = TradingSignal.objects.select_for_update().filter(
            ins_code=code, state="WAITING_CONFIRMATION", session_date__lte=day,
        ).order_by("pk")
        for prior in pending:
            if prior.session_date.isoformat() < day:
                advance(prior, "EXPIRED", "newer_observed_session")
            elif prior.strategy not in detected and snapshot.retrieved_at > prior.snapshot.retrieved_at:
                advance(prior, "INVALIDATED", "revised_source_evidence")
        for strategy in detected.values():
            if row["status"] != "WATCH":
                continue
            signal, created = TradingSignal.objects.get_or_create(
                ins_code=code, strategy=strategy["strategy"], version=strategy["version"], session_date=day,
                defaults={"snapshot": snapshot, "symbol": row["symbol"],
                          "action": "WATCH", "state": "CREATED", "plan": row["plan"]},
            )
            if created:
                SignalEvent.objects.create(signal=signal, state="CREATED", reason="observed_research_hypothesis")
                advance(signal, "WAITING_CONFIRMATION", "execution_and_validation_gates")
                created_count += 1
    return created_count
