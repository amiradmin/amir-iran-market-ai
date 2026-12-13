# Repository instructions

- Build evidence-based decision support for manual trading. Organize the dashboard around market conditions, opportunities for investigation, risks, and decision readiness. Keep raw records in the secondary Market Data section.
- Separate source observations, interpretations, forecasts, and decisions. Explain indicators and the evidence for and against an investment hypothesis in Persian. Keep explanations available through progressive disclosure.
- Show `INSUFFICIENT_DATA` when evidence requirements fail and `NOT_READY` when a capability cannot produce a supported result. Never invent scores, probabilities, signals, forecasts, or real market observations.
- Keep automated order placement and real-money execution out of scope. Forecasters require causal features and historical evaluation before any forecast is exposed.
- Use English for source code and technical documentation. Preserve original Persian instrument labels in configuration.
- Keep credentials out of Git, logs, API responses, and frontend bundles. Label synthetic fixtures and isolate them from collection and serving paths.
- Preserve source timestamps, retrieval times, revisions, and provenance. Never use a historical bar before the time its observed version was available. Distinguish an inferred event time from verified publication time.
- Record explicit units, including IRR only when confirmed. Raw native quotes with an unverified currency scale must remain labeled and must not enter currency-dependent features.
- Keep candidate TSETMC endpoints and unresolved semantics documented. Run the applicable checks in the README and report observed results.
- Put trading recommendations first and base ownership exclusively on the explicitly labeled paper portfolio until a verified ownership source exists.
- Record prospective signals and their source snapshot before any outcome. Keep strategy versions, lifecycle events, manual fill assumptions, and post-cost outcomes traceable.
- Keep experimental rules out of BUY, SELL, HOLD, and eligible rankings. Release gates require reproducible chronological out-of-sample evidence, a complete risk plan, and verified execution restrictions.
- Prioritize swing research over one to five sessions until intraday sources and execution conditions are verified. Evaluate the five-to-ten-session extension separately. Never manufacture intraday bars from daily OHLCV.
- Keep overall opportunity quality separate from entry readiness. Neither may publish a score, probability, or recommendation until its evidence is validated. EasyTrader is a manual execution destination only.
- Serve technical features from the snapshot known at the requested time and suppress price-window features when the reference chain is insufficient. Report verified coverage separately from calendar completeness.
