# Trading decision engine

The system supports manual EasyTrader decisions. The flow is sourced observations, research hypotheses, validated opportunity quality, entry confirmation, execution and risk checks, then a paper plan. The user makes the execution decision.

`/api/trading/recommendations` defaults to SWING. INTRADAY is an independent mode with its own blockers. BUY, SELL and HOLD remain gated. SELL and HOLD depend on known ownership. A paper position is separate from any real holding in EasyTrader.

Opportunity score and entry readiness are separate `NOT_READY` results. A research candidate can be WATCH without being eligible to buy. A validated scoring method must be fitted and tested chronologically. Neither timestamps nor unavailable levels are inferred from the data.

Signal, lifecycle and plan persistence remain governed by [Architecture](ARCHITECTURE.md). Execution-price zones, timing, sizing, targets, and stops require verified sources and validated tactics before they can populate a plan.
