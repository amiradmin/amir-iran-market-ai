# Amir Iran Market AI

Phase 1.1 provides local infrastructure for Iranian market research and manual trading decisions. The Persian dashboard displays service health and historical TSETMC trading volume and trade count for the configured watchlist. It retrieves the data on page load.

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
| `GET http://127.0.0.1:8000/api/watchlist/market-data` | Most recent traded session before today within each verified instrument’s five returned TSETMC daily rows |

Use `docker compose down` to stop the stack. The database volume persists across ordinary restarts and shutdowns. PostgreSQL uses its initialization settings when it creates a fresh data directory. Changing the password in `.env` later requires changing the existing database role password as well.

## Development checks

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q backend tests
npm --prefix frontend ci
npm --prefix frontend run build
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/health/db
curl -fsS http://127.0.0.1:8000/api/watchlist
curl -fsS http://127.0.0.1:8000/api/watchlist/market-data
```

See [Architecture](docs/ARCHITECTURE.md) for formulas and module ownership, [Data sources](docs/DATA_SOURCES.md) for provenance requirements, and the [Roadmap](ROADMAP.md) for planned phases.
