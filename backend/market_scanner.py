"""Market-wide swing research using verified instrument types and dated observations."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime

from backend.decision import scan_instrument
from backend.decision_store import current_positions, latest_snapshots
from backend.instruments import instrument_reference
from backend.intelligence import VOLUME_LOOKBACK
from backend.market_watch import Snapshot, search_text
from backend.models import MarketDailySnapshot

PAGE_SIZE = 30
_EQUITY_PREFIX = {(1, 300): "IRO1", (2, 303): "IRO3"}
_STATUS_ORDER = {"BUY": 0, "WATCH": 1, "WAIT": 2, "AVOID": 3, "INSUFFICIENT_DATA": 4}


def verified_classification(row: dict, references: dict) -> dict | None:
    known = references.get(row["ins_code"])
    if known is not None:
        return known.get("classification")

    prefix = _EQUITY_PREFIX.get((row["flow"], row["type_code"]))
    identity = row.get("instrument_id") or ""
    if prefix and re.fullmatch(prefix + r"[A-Z0-9]{4}0001", identity):
        return {"type": "equity", "source": "tsetmc_ordinary_equity_identity"}
    return None


def research_row(market_row: dict, classification: dict, bars: list[dict], quantity: int,
                 retrieved_at: datetime | None, as_of: datetime, latest_day: str | None,
                 market_status: str) -> dict:
    observation = scan_instrument(market_row["symbol"], {"classification": classification},
                                  bars, quantity, retrieved_at, as_of)
    facts = observation["features"]
    plan = observation["plan"]
    blockers = []
    if len(bars) < VOLUME_LOOKBACK + 1:
        blockers.append("daily_history")
    if not latest_day or not bars or bars[-1]["session_date"] != latest_day:
        blockers.append("latest_session")
    if not bars or facts["momentum"] is None:
        blockers.append("previous_close")
    if facts["trend"] is None and classification["type"] in ("equity", "equity_fund", "leveraged_fund"):
        blockers.append("trend_window")
    if classification["type"] in ("gold_fund", "fixed_income_fund", "leveraged_fund", "equity_fund"):
        blockers.append("fund_context")
    if market_status == "STALE":
        blockers.append("market_snapshot_stale")
    blockers.extend(("entry_confirmation", "strategy_validation", "execution_freshness",
                     "execution_liquidity", "market_restrictions", "net_reward_risk"))
    status = observation["status"]
    if "daily_history" in blockers or "latest_session" in blockers:
        status = "INSUFFICIENT_DATA"
    elif market_status == "STALE" and status != "INSUFFICIENT_DATA":
        status = "WAIT"

    return {
        "ins_code": market_row["ins_code"], "symbol": market_row["symbol"], "name": market_row["name"],
        "classification": classification["type"], "status": status, "readiness": "NOT_READY",
        "features": {"relative_volume": facts["relative_volume"], "momentum": facts["momentum"]},
        "observation_session": plan["data_freshness"]["session_date"],
        "history_retrieved_at_utc": plan["data_freshness"]["retrieved_at_utc"],
        "accepted_sessions": len(bars), "missing_confirmations": blockers,
    }


def scan_market(snapshot: Snapshot, market_status: str, as_of: datetime, query: str, status: str, page: int) -> dict:
    references = {row["ins_code"]: row for row in instrument_reference().values()}
    market_days = list(MarketDailySnapshot.objects.filter(retrieved_at__lte=as_of)
                       .order_by("-session_date", "-retrieved_at", "-pk")
                       .distinct("session_date")[:VOLUME_LOOKBACK + 1])
    individual = latest_snapshots(list(references), as_of)
    all_days = [item.session_date.isoformat() for item in market_days]
    all_days.extend(item.bars[-1]["session_date"] for item in individual.values() if item.bars)
    latest_day = max(all_days, default=None)
    quantities = {fill.ins_code: fill.remaining_quantity for fill in current_positions(as_of)}
    rows = []
    term = search_text(query)

    for row in snapshot.rows:
        kind = verified_classification(row, references)
        if kind is None:
            continue
        code = row["ins_code"]
        curated = individual.get(code)
        dated = [item for item in reversed(market_days) if code in item.bars]
        if curated and curated.bars and (not dated or curated.bars[-1]["session_date"] >= dated[-1].session_date.isoformat()):
            bars, retrieved = curated.bars, curated.retrieved_at
        else:
            bars = [item.bars[code] for item in dated]
            retrieved = dated[-1].retrieved_at if dated else None

        finding = research_row(row, kind, bars, quantities.get(code, 0), retrieved, as_of, latest_day, market_status)
        rows.append(finding)

    counts = Counter(row["status"] for row in rows)
    matches = [
        row for row in rows
        if (not status or row["status"] == status)
        and (not term or any(term in search_text(row[key]) for key in ("symbol", "name", "ins_code")))
    ]
    matches.sort(key=lambda row: (_STATUS_ORDER.get(row["status"], 5), row["symbol"], row["ins_code"]))
    pages = max(1, (len(matches) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, pages)
    offset = (page - 1) * PAGE_SIZE
    return {
        "rows": matches[offset:offset + PAGE_SIZE], "page": page, "pages": pages, "matched": len(matches),
        "status_counts": counts, "market_instruments": len(snapshot.rows), "eligible_instruments": len(rows),
        "unclassified_or_excluded": len(snapshot.rows) - len(rows),
        "market_status": market_status, "universe_retrieved_at_utc": snapshot.retrieved_at.isoformat(),
        "latest_observed_session": latest_day, "bulk_sessions": len(market_days),
        "ready_entries": 0, "opportunity_score": {"status": "NOT_READY", "value": None},
    }
