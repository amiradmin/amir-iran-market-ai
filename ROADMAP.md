# Roadmap

The product helps a person investigate an instrument and determine which evidence is still needed for a manual trading decision.

| Phase | Deliverable | Evidence required to advance |
| --- | --- | --- |
| 1.1 | Local Compose stack, health dashboard, watchlist, and baseline indicators | Reproducible service and unit checks |
| 1.2 | Verified instrument identity, historical OHLCV snapshots, and Persian deterministic observations | Instrument match, source fields and provenance, dated records, causal comparisons, and explicit abstention |
| 1.3 | Trading Recommendations dashboard, instrument-specific research rules, prospective signal lifecycle, local paper portfolio, and chronological outcome reports | Distinguishable experimental status, traceable snapshots, costs and fill quality, and no active Buy, Hold, or Sell without independent validation |
| 1.4 | Verified executable quotes and restrictions, risk plans, independent strategy validation, and ranking | Verified denomination, corporate actions, session and liquidity constraints, portfolio limits, an untouched chronological holdout with representative execution, and comparison to baselines |
| Later | Market regime, forecasting, and historical forecast evaluation | Verified broader inputs, immutable issued forecasts, calibrated uncertainty, and reproducible chronological evaluation |

Trading remains manual. Six Phase 1.3 rules are present as research modules. They remain experimental or disabled while evidence is incomplete.

## Short-term delivery order

1. **Daily data and features** — Expand verified TSETMC coverage, report actual and reference-continuous sessions, and validate bounded technical indicators.
2. **Session and context** — Verify calendars, corporate adjustments, denomination, market benchmarks, historical execution constraints, and intraday trade ordering before building intraday bars or market regime labels.
3. **Swing strategy validation** — Freeze configurable rules by instrument type, then evaluate one-to-five-session hypotheses using walk-forward splits and net-of-cost baselines. Test the five-to-ten-session extension independently.
4. **Plans and paper risk** — Add qualified entry and exit plans, sizing, paper capital protection, validated ranking, and distinct entry readiness.
5. **Forecasts and alerts** — Enable horizon-specific models after independent performance checks. Introduce deduplicated alerts only after reliable prospective event detection.
