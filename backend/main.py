from __future__ import annotations

import json
import os
from pathlib import Path

import psycopg
from fastapi import FastAPI, Response

app = FastAPI(title="Amir Iran Market AI")
WATCHLIST = Path(__file__).resolve().parents[1] / "config" / "watchlist.json"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/health/db")
def database_health(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    try:
        with psycopg.connect(
            connect_timeout=3,
            sslmode=os.getenv("PGSSLMODE", "prefer"),
            options="-c statement_timeout=1500",
        ) as connection:
            extension = connection.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'"
            ).fetchone()
    except psycopg.Error:
        response.status_code = 503
        return {"status": "unavailable", "reason": "database_check_failed"}

    if extension is None:
        response.status_code = 503
        return {"status": "unavailable", "reason": "timescaledb_extension_missing"}
    return {"status": "ok", "timescaledb_version": extension[0]}


@app.get("/api/watchlist")
def watchlist() -> list[str]:
    return json.loads(WATCHLIST.read_text(encoding="utf-8"))
