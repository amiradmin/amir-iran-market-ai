# Amir Iran Market AI

Amir Iran Market AI is an AI-powered short-term trading decision support platform for the Iranian financial market. It helps the user investigate what to buy or sell, when, at what price, in what size, and for how long. It explains the evidence and why a plan is withheld. The user executes trades manually through EasyTrader.

The Persian Trading Center defaults to swing research over one to five sessions, with a five-to-ten-session extension reserved for separately validated strategies. The independent intraday mode remains data-gated. Raw records are in the secondary Market Data section. Current hypotheses are experimental, and opportunity score and entry readiness separately display `NOT_READY`.

## Start the stack

Install Docker Engine with Docker Compose v2. Compose runs Django under Gunicorn, serves the compiled React dashboard through Nginx, and runs PostgreSQL 16 with TimescaleDB. Create a local environment file with restricted permissions, then set the database password to a unique local value.

```sh
(umask 077; cp -n .env.example .env)
```

```sh
docker compose config --quiet
docker compose up --build --wait --wait-timeout 120
docker compose ps

docker compose exec backend python -m django check
```

Open [the dashboard](http://127.0.0.1:5173). If you alter the published ports in `.env`, use those port numbers in the URLs below. Edit `config/watchlist.json` to change the symbols and run `docker compose up --build -d` to rebuild the backend.

| Endpoint | Purpose |
| --- | --- |
| `GET http://127.0.0.1:8000/api/health` | Django liveness |
| `GET http://127.0.0.1:8000/api/health/db` | Executes a database query and requires the TimescaleDB extension. Returns HTTP 503 on failure. |
| `GET http://127.0.0.1:8000/api/watchlist` | Configured ticker labels |
| `GET http://127.0.0.1:8000/api/market/watch` | TSETMC market-wide snapshot with search, flow filter, sort, and pagination |
| `GET http://127.0.0.1:8000/api/trading/recommendations` | Ownership-aware research states, daily coverage, and technical features. Pass `?trading_mode=INTRADAY` for the separate intraday readiness response. |
| `GET http://127.0.0.1:8000/api/trading/signals` | Prospective research signals, lifecycle history, and linked paper outcomes |
| `GET/POST http://127.0.0.1:8000/api/trading/paper-portfolio` | Read the local paper book or record a manual paper fill. POST requires a CSRF token. |
| `GET http://127.0.0.1:8000/api/intelligence` | Stored watchlist observations, OHLCV provenance, and analytical readiness |
| `GET http://127.0.0.1:8000/api/watchlist/market-data` | Most recent traded session before today within each verified instrument’s five returned TSETMC daily rows |

Use `docker compose down` to stop the stack. The database volume persists across ordinary restarts and shutdowns. PostgreSQL uses its initialization settings when it creates a fresh data directory. Changing the password in `.env` later requires changing the existing database role password as well.

## Collect and inspect historical data

Django applies database migrations on startup. Run the collector from the project directory and refresh the dashboard to inspect the new snapshots:

```sh
docker compose exec backend python -m django collect_tsetmc_history
```

A successful collection requests up to 120 recent TSETMC rows per watchlist symbol and stores the validated records. The app preserves the original session date and source clock, UTC retrieval time, source URL, and response digest. Native open, high, low, and closing prices retain their source scale while the currency is unverified. The dashboard computes a close-change observation only when the reported previous-close reference matches the preceding retained close, and relative volume only when five earlier valid sessions are available. Elevated volume is a prompt for investigation.

## Scan signals and record paper fills

```sh
docker compose exec backend python -m django scan_trading
```

To supply the market-wide research scanner with date-checked daily history, run this after collecting the per-instrument snapshots:

```sh
docker compose exec backend python -m django collect_market_scan_history --sessions 45 --top-up
```

Open [the market scanner](http://127.0.0.1:5173/?trading_mode=SWING#market-scanner). It lists eligible instrument identities from TSETMC and explains each experiment’s entry conditions. The collector reuses verified dates. The scan reports a 21-session trend only when the recent previous-close references are continuous. The read-only `/api/trading/market-scanner` endpoint accepts `q`, `status`, and `page`. The separate prospective signal command retains its existing curated scope.

Run the scan after collection. It records experimental WATCH hypotheses prospectively against their exact source snapshot and keeps the original creation times. Repeating the scan for the same instrument, rule version, and session does not create duplicates. Refresh the Persian dashboard to see the observations and signal history.

The local paper portfolio accepts manually supplied requested and filled quantities, explicit IRR prices and fees, and an optional link to a research signal. Use zero filled quantity to record an unsuccessful attempt. Partial fills affect holdings only by their recorded filled quantity. Open holdings, cost-basis exposure, and realized net results remain separate from market forecasts. There is no brokerage connection or automatic order placement.

Run the chronological paper-outcome report with explicit UTC boundaries. Set the split before reviewing the holdout results.

```sh
docker compose exec backend python -m django evaluate_paper_signals \
  --strategy volume_confirmation --rule-version 1.3.0 \
  --split 2026-12-13T00:00:00Z --through "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

This report separates closed exercises observed before the split from exercises initiated in the holdout, excludes overlapping and backfilled evidence, and reports costs and net outcomes. Manual paper outcomes are research evidence. They cannot activate a strategy.

## Development checks

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q backend tests
npm --prefix frontend ci
npm --prefix frontend run build
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/health/db
curl -fsS http://127.0.0.1:8000/api/watchlist
curl -fsS http://127.0.0.1:8000/api/trading/recommendations
curl -fsS http://127.0.0.1:8000/api/trading/signals
curl -fsS http://127.0.0.1:8000/api/trading/paper-portfolio
curl -fsS http://127.0.0.1:8000/api/intelligence
curl -fsS http://127.0.0.1:8000/api/watchlist/market-data
```

See [Architecture](docs/ARCHITECTURE.md) for formulas and module ownership, [Data sources](docs/DATA_SOURCES.md) for provenance requirements, and the [Roadmap](ROADMAP.md) for planned phases.

## Trading research references

- [Trading strategies](docs/TRADING_STRATEGIES.md)
- [Decision engine](docs/DECISION_ENGINE.md)
- [Risk management](docs/RISK_MANAGEMENT.md)
- [Backtesting](docs/BACKTESTING.md)
- [Model validation](docs/MODEL_VALIDATION.md)
