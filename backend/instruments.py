from __future__ import annotations

import json
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def watchlist_symbols() -> list[str]:
    return json.loads((CONFIG_DIR / "watchlist.json").read_text(encoding="utf-8"))


def instrument_reference() -> dict:
    rows = json.loads((CONFIG_DIR / "tsetmc_instruments.json").read_text(encoding="utf-8"))
    return {row["symbol"]: row for row in rows}
