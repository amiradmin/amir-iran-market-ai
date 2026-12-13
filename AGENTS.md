# Repository instructions

- Use English for source code and technical documentation. Preserve original Persian instrument labels in configuration.
- Never fabricate real market data. Clearly label synthetic fixtures and isolate them from collection and serving paths.
- Keep credentials out of Git, logs, API responses, and frontend bundles.
- Preserve source timestamps and provenance. Record when information first became available and use that time in historical joins.
- Record explicit units, including IRR, per-unit prices, and any source conversion.
- Guard against look-ahead bias and data leakage. Keep feature inputs causal and validation time-ordered.
- Keep trading decisions manual. Phase 1.1 excludes model training.
- Treat unverified TSETMC endpoints as candidate sources and document their verification status.
- Run the applicable checks in the README and report observed results.
