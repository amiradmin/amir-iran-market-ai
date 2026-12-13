# Architecture

Vite builds the React dashboard during the image build. Nginx serves the compiled assets and proxies same-origin API requests to Django over the Compose network. Gunicorn runs Django, and the database health endpoint uses Django’s PostgreSQL connection to query the TimescaleDB extension catalog. Liveness is independent of database readiness. The dashboard refreshes its service status every 15 seconds.

| Directory | Ownership |
| --- | --- |
| `backend/` | Django routes, read-only TSETMC access, and pure quantitative functions |
| `frontend/` | Persian React dashboard, Vite build, and Nginx API proxy |
| `collectors/` | Reserved for source adapters and provenance capture |
| `models/` | Reserved for future forecasting work |
| `backtesting/` | Reserved for point-in-time historical replay and evaluation |
| `config/` | Watchlist and database initialization |
| `tests/` | Unit tests using explicitly labeled synthetic inputs |
| `docs/` | Architecture and source verification notes |

PostgreSQL stays on the Compose network. The dashboard and API bind to host loopback. Compose enables TimescaleDB on first initialization and stores the database in a named volume.

## Quantitative contracts

| Indicator | Formula | Output |
| --- | --- | --- |
| Relative trading volume | Observed share or unit volume divided by historical mean volume for comparable periods | Ratio |
| Last price deviation | (Last price − closing price) / closing price | Fraction |
| Individual buyer-to-seller power | (Individual buy volume / buyer count) / (individual sell volume / seller count) | Ratio |
| Net individual money flow | Individual buy traded value − individual sell traded value | IRR |
| Domestic gold return baseline | (Current domestic gold price − prior price) / prior price for the same instrument and denomination | Fraction |

Missing inputs and zero denominators return `None`. Negative, nonfinite, and nonnumeric inputs raise `ValueError`, as do fractional participant counts or outputs that overflow. Zero traded value remains valid for money flow. Supply actual traded values in IRR when calculating money flow.

Callers own the point-in-time input selection. For intraday relative volume, use prior observations at the same elapsed session time. For price deviation, use the close value already available at the observation time. For gold returns, use a prior and current quote from the same domestic series with the same unit and a time window aligned to the research decision. Preserve both observation time and first availability time to enforce as-of joins. Fit any future preprocessing on training periods only.

## Decision support and engine boundaries

The primary dashboard answers what changed, which instruments merit investigation, and what evidence is missing. Raw Market Data is a separate, expandable section. Persian explanations distinguish the observation from its interpretation. Forecast and decision sections report readiness separately so watchlist activity cannot be mistaken for an actionable signal.

| Engine | Responsibility and evidence gate | Current state |
| --- | --- | --- |
| Market Intelligence Engine | Validate source records, preserve provenance and known availability, and produce traceable facts | Django command collects TSETMC daily snapshots with source URL, raw date and clock, full response digest, and UTC observation time |
| Feature Engineering Engine | Transform observations with explicit lookbacks, units, and causal availability | Relative volume uses five preceding valid traded sessions from the snapshot. Close change requires the reported previous-close reference to match the preceding retained close. |
| Opportunity Ranking Engine | Compare explicit hypotheses using comparable evidence and counterevidence | Elevated volume surfaces a symbol for investigation. No rank or opportunity score is calculated. |
| Market Regime Engine | Evaluate broad market and liquidity context against a verified universe | `INSUFFICIENT_DATA` |
| Forecasting Engine | Produce timestamped, horizon-specific forecasts and uncertainty only after passing evaluation | `NOT_READY` |
| Risk Management Engine | Evaluate liquidity, costs, exits, size limits, data quality, and corporate action exposure | Qualitative evidence limitations are shown. Quantified risk and sizing remain gated. |
| Decision Support Engine | Assemble evidence, counterevidence, entry or exit prerequisites, and invalidation conditions for a human | Entry and exit are `NOT_READY`. Current guidance lists evidence requirements. |
| Forecast Evaluation Engine | Compare forecasts as issued with realized outcomes and simple baselines under chronological replay | `INSUFFICIENT_DATA` |

PostgreSQL stores append-only observations in a regular Django-managed table in the TimescaleDB-enabled database. One successful collection per instrument records the validated OHLCV rows available in that response. A partial failure leaves prior successful observations available. The read endpoint uses the most recently retrieved snapshot for each current instrument code and shows its retrieval time. It does not infer a provider publication time. A snapshot of old history retrieved today cannot establish that its contents were knowable on the original trading dates. Before evaluation, add an explicit as-of retrieval cutoff, coverage and freshness checks, corporate-action policies, and reproducible chronological replay.

Native OHLC prices retain source precision as decimal strings and carry an unverified quote-scale label. The dashboard neither labels them IRR nor computes money amounts. Relative volume uses the same instrument and unit on both sides. Percentage price changes cancel the common quote scale, while a previous-close continuity check avoids crossing obvious reference changes. That check does not establish full corporate-action adjustment.

## Phase 1.3 trading decisions

The recommendation API separates research detection, confirmation, ownership-aware position management, exit, and ranking. For an owned paper position, missing validation or execution evidence yields WAIT or INSUFFICIENT_DATA rather than a misleading HOLD or SELL. The unowned path can surface WATCH. BUY requires confirmation, verified current inputs, a validated strategy, a usable plan, and cleared execution restrictions. AVOID requires a documented restriction for an unowned instrument. An unknown ownership state abstains. The current service has no validated strategies or verified execution inputs and therefore emits no actionable recommendations.

Eligible plans are ordered by validated net return, executable liquidity, lower potential risk, and greater expected net reward. This is a lexicographic policy with visible inputs and a stable symbol tie-breaker. Missing values exclude a candidate. The existing watchlist order is retained for unranked research candidates.

### Research modules

The strategy registry pins rules to version 1.3.0. Detection is separate from permission to publish executable recommendations.

| Strategy | Applicable instruments | Research entry condition | Exit or invalidation | Validation |
| --- | --- | --- | --- | --- |
| Trend Pullback | Equity, equity fund, leveraged fund | Prior five-close mean above prior 20-close mean, latest close below the prior 20-close mean, and positive daily price momentum | Check for trend loss and independent risk rules | Experimental |
| Breakout Confirmation | Equity, equity fund, leveraged fund | Close above the prior 20-session high and volume above the prior five-session mean | Failed breakout or independent risk exit | Experimental |
| Mean Reversion | Equity, equity fund | Price below the prior 20-close mean by more than prior daily return volatility, with positive daily momentum | Mean recovery or fresh downside break | Experimental |
| Gold Fund Valuation | Gold fund | Verified discount to NAV and an independently supported gold and FX confirmation | Discount closure, stale NAV, or confirmation breakdown | Experimental, inputs missing |
| Volume Confirmation | All five instrument types | Current volume exceeds the prior five traded sessions' mean | Volume confirmation lost or an independent exit rule | Experimental, never a stand-alone entry |
| Risk-Based Exit | All five instrument types with a position | Existing position and usable executable-price and stop evidence | A qualifying executable bid reaches the recorded stop. Missing position or book evidence invalidates the check. | Disabled for missing inputs |

Available price-derived inputs are previous-close-checked momentum, relative volume, and prior-window trend, volatility, and high/low references where the full price series has reference continuity. Use unadjusted price history cautiously, since continuity checks alone cannot prove the adjustments. High/low references remain in native quote scale and cannot populate executable plans. Historical volatility is the unannualized sample standard deviation of past simple daily changes, excluding the analyzed session. Fixed-income funds use volume as an activity observation while distribution, yield, and NAV checks remain open. Equity funds require NAV and a reference index, leveraged funds also require leverage terms, gold funds require NAV and gold/FX, and equities require corporate-action and benchmark context.

The input registry keeps timestamped client-type ratios and money flow, broad market regime, NAV and premium, gold prices and FX, sentiment, and forecasting disabled. TSETMC historical client-type endpoints have sample responses. Distinct-participant definitions, currency scale for traded value, and causal data alignment still need verification before those metrics drive decisions. Execution gates separately cover costs, spreads, executable liquidity, price limits, queues, suspensions, session constraints, portfolio exposure, and failed or partial fills.

### Prospective lifecycle and paper evaluation

Django records a signal against a specific stored source snapshot and rule version before any linked paper fill. Signal creation and lifecycle changes have append-only event records. Experimental hypotheses start CREATED and move to WAITING_CONFIRMATION. A newer observed session expires pending hypotheses. A same-session revision can invalidate an affected hypothesis. A manual paper fill can make a linked research exercise ACTIVE. Closing that exercise records a net outcome. TARGET_REACHED and STOP_REACHED require a recorded plan with a price threshold and a full linked paper exit that meets it. The current plans cannot meet those requirements, and a normal experiment closes as CLOSED.

Paper book writes serialize through a single local portfolio lock. An idempotency ID prevents double entry on retries. Partial or failed fills are preserved, and a sale cannot exceed held quantity. Weighted-average cost basis includes buy fees, and realized proceeds deduct sell fees. Exposure shown in the UI is the share of open cost basis. It is not marked to market or an executable position-size limit. The dashboard and API are loopback-only, and state-changing API requests are CSRF-protected. Prices, fees, and fill quantities in the ledger are user-entered IRR assumptions.

The chronological report uses frozen rule versions and known source, signal, entry, closure, and outcome times. Training observations must have finished before the split. Holdout observations must originate at or after the split and be known by the cutoff. Overlap and reverse chronology are excluded. Results report counts, costs, and net returns. A manual paper outcome cannot certify strategy efficacy, and a historical price touching a level is not evidence that an exit filled. Activation requires an independent protocol, sufficient point-in-time data, costs and fill constraints, a baseline comparison, and holdout review.

## Short-term mode isolation

The recommendations endpoint defaults to SWING and can serve an independent INTRADAY readiness response. Daily features and swing hypotheses are never exposed as intraday evidence. Paper ownership, recorded signals, and market data remain shared read surfaces. In the browser, the selected mode is represented in the URL query. Browser storage retains the preferred mode, selected Market Data instrument, and disclosure states for plans, rules, evidence, and history.

The daily collector appends up to 120 accepted rows per requested instrument snapshot. The recommendation API reports first and last session, accepted count, source URL, and the length of the latest previous-close-compatible chain. This distinguishes available history from usable feature warmup. Calendar completeness, point-in-time corporate adjustments, and executable freshness are still open. No schema migration was needed to extend the stored snapshot window.
