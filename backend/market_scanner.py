"""Market-wide swing research using verified instrument types and dated observations."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

from django.core.cache import cache

from backend.decision import scan_instrument
from backend.decision_store import current_positions, latest_snapshots
from backend.instruments import instrument_reference
from backend.intelligence import VOLUME_LOOKBACK
from backend.market_watch import Snapshot, search_text
from backend.models import MarketDailySnapshot
from backend.strategies import TREND_WINDOW
from backend.swing_features import continuous_suffix, technical_features, FEATURE_PERIODS
from statistics import median

PAGE_SIZE = 30
MARKET_HISTORY_WINDOW = 120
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
    suffix = continuous_suffix(bars)
    continuous_count = len(suffix)
    technical = technical_features(suffix)
    # Prior 20 sessions only: avoid including the evaluated close in its reference levels.
    prior = suffix[-21:-1] if continuous_count >= 21 else []
    close = Decimal(suffix[-1]['close']) if suffix else None
    technical.update({
        'prior20_support_distance': float(close / min(Decimal(b['low']) for b in prior) - 1) if prior else None,
        'prior20_resistance_distance': float(close / max(Decimal(b['high']) for b in prior) - 1) if prior else None,
        'median_trade_count20': median([b['trade_count'] for b in bars[-20:]]) if len(bars) >= 20 else None,
    })
    trend_points = []
    if continuous_count >= TREND_WINDOW:
        window = suffix[-TREND_WINDOW:]
        first = Decimal(window[0]["close"])
        trend_points = [float(Decimal(item["close"]) / first - 1) for item in window]
    blockers = []
    if len(bars) < VOLUME_LOOKBACK + 1:
        blockers.append("daily_history")
    if not latest_day or not bars or bars[-1]["session_date"] != latest_day:
        blockers.append("latest_session")
    if not bars or facts["momentum"] is None:
        blockers.append("previous_close")
    if facts["trend"] is None and classification["type"] in ("equity", "equity_fund", "leveraged_fund"):
        blockers.append("trend_history" if len(bars) < TREND_WINDOW else "trend_continuity")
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
        "accepted_sessions": len(bars), "trend_continuous_sessions": continuous_count,
        "trend_status": "AVAILABLE" if continuous_count >= TREND_WINDOW else "INSUFFICIENT_DATA",
        "entry_diagnostics": observation["entry_diagnostics"],
        "trend_points": trend_points, "missing_confirmations": blockers,
        "technical": technical,
        "technical_status": {name: "AVAILABLE" if value is not None else "INSUFFICIENT_DATA" for name, value in technical.items()},
    }


def scan_market(snapshot: Snapshot, market_status: str, as_of: datetime, query: str, status: str, page: int) -> dict:
    references = {row["ins_code"]: row for row in instrument_reference().values()}
    universe = [(row, verified_classification(row, references)) for row in snapshot.rows]
    eligible = [(row, kind) for row, kind in universe if kind is not None]
    day_ids = tuple(MarketDailySnapshot.objects.filter(retrieved_at__lte=as_of)
                    .order_by("-session_date", "-retrieved_at", "-pk")
                    .distinct("session_date").values_list("pk", flat=True)[:MARKET_HISTORY_WINDOW])
    key = "market-scanner:days:" + ",".join(map(str, day_ids))
    # LocMem shares the decoded JSON between requests. The key must fit cache backend limits.
    cache_key = sha256(key.encode()).hexdigest()
    market_days = cache.get_or_set(
        cache_key,
        lambda: list(MarketDailySnapshot.objects.filter(pk__in=day_ids).order_by("-session_date")),
        timeout=120,
    )
    individual = latest_snapshots([row["ins_code"] for row, _ in eligible], as_of)
    all_days = [item.session_date.isoformat() for item in market_days]
    all_days.extend(item.bars[-1]["session_date"] for code, item in individual.items() if code in references and item.bars)
    latest_day = max(all_days, default=None)
    quantities = {fill.ins_code: fill.remaining_quantity for fill in current_positions(as_of)}
    rows = []
    term = search_text(query)
    eligible_codes = set()

    for row, kind in eligible:
        code = row["ins_code"]
        eligible_codes.add(code)
        curated = individual.get(code)
        dated = [item for item in reversed(market_days) if code in item.bars]
        use_individual = curated and curated.bars and (
            not dated or curated.bars[-1]["session_date"] > dated[-1].session_date.isoformat()
            or (curated.bars[-1]["session_date"] == dated[-1].session_date.isoformat()
                and (code in references or len(curated.bars) > len(dated)))
        )
        if use_individual:
            bars, retrieved = curated.bars, curated.retrieved_at
        else:
            bars = [item.bars[code] for item in dated]
            retrieved = dated[-1].retrieved_at if dated else None

        finding = research_row(row, kind, bars, quantities.get(code, 0), retrieved, as_of, latest_day, market_status)
        rows.append(finding)

    # Experimental triage, not a probability or executable recommendation.
    from bisect import bisect_right
    activity = sorted(row["technical"]["median_trade_count20"] for row in rows
                      if row["classification"] == "equity" and row["technical"]["median_trade_count20"] is not None)
    screen_counts = Counter()
    shortlist = []
    for row in rows:
        t = row["technical"]
        rsi, atr, adx, ema, volume, trades = (t["rsi14"], t["atr14_fraction"], t["adx14"],
                                             t["ema20_distance"], row["features"]["relative_volume"],
                                             t["median_trade_count20"])
        blockers = []
        if row["classification"] != "equity":
            blockers.append("equity_only")
        if row["status"] != "WATCH":
            blockers.append("not_watch")
        if market_status != "OBSERVED" or not latest_day or row["observation_session"] != latest_day:
            blockers.append("latest_session")
        if row["trend_continuous_sessions"] < 34 or any(v is None for v in (rsi, atr, adx, ema, volume, trades)):
            blockers.append("technical_history")
        percentile = bisect_right(activity, trades) / len(activity) if activity and trades is not None and row["classification"] == "equity" else None
        if not blockers:
            for condition, reason in ((0.01 <= atr <= 0.06, "atr_range"), (35 <= rsi <= 75, "rsi_range"),
                                      (adx >= 20, "adx_min"), (volume >= 1.2, "relative_volume"),
                                      (0 <= ema <= 0.08, "ema_distance"), (percentile is not None and percentile >= 0.5, "activity_percentile")):
                if not condition:
                    blockers.append(reason)
        screen_counts.update(blockers)
        row["research_screen"] = {"status": "EXCLUDED" if blockers else "PASSED", "reasons": blockers,
                                  "activity_percentile": percentile, "score": None}
        if blockers:
            continue
        parts = {
            "trend": 20 * min(adx / 50, 1),
            "momentum": 20 * max(0, 1 - abs(rsi - 60) / 30),
            "volume": 20 * min(volume / 3, 1),
            "activity": 15 * percentile,
            "volatility": 10 * max(0, 1 - abs(atr - 0.03) / 0.03),
            "price_location": 15 * (1 - ema / 0.08),
        }
        row["research_screen"].update(score=round(sum(parts.values()), 2), components={k: round(v, 2) for k, v in parts.items()})
        shortlist.append(row)
    shortlist.sort(key=lambda row: (-row["research_screen"]["score"], row["symbol"], row["ins_code"]))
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
        "trend_required_sessions": TREND_WINDOW,
        "session_coverage": [
            {"date": item.session_date.isoformat(), "instruments": sum(code in item.bars for code in eligible_codes)}
            for item in reversed(market_days[:TREND_WINDOW])
        ],
        "history_coverage": {
            "valid_window": sum(row["accepted_sessions"] >= TREND_WINDOW for row in rows),
            "continuous_window": sum(row["trend_status"] == "AVAILABLE" for row in rows),
        },
        "technical_coverage": {name: sum(row["technical"].get(name) is not None for row in rows) for name in (*FEATURE_PERIODS, "prior20_support_distance", "prior20_resistance_distance", "median_trade_count20")},
        "research_screening": {"version": "equity_trend_research_v1", "status": "EXPERIMENTAL", "passed": len(shortlist), "blocker_counts": dict(screen_counts), "top_candidates": shortlist[:20]},
        "ready_entries": 0, "opportunity_score": {"status": "NOT_READY", "value": None},
    }
