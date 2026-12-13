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
