"""Candidate TSETMC market overview feeds. General venue labels only.
Neither the title nor lastDataHEven establishes option trading permission.
"""
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
import json
from urllib.request import Request, urlopen

from backend.options_coverage import identity, same_day
from backend.options_quality import positive


def venue(flow):
    url = f"https://cdn.tsetmc.com/api/MarketData/GetMarketOverview/{flow}"
    try:
        req = Request(url, headers={"User-Agent":"Mozilla/5.0", "Referer":"https://www.tsetmc.com/"})
        with urlopen(req, timeout=3) as response:
            raw = response.read(65537)
        if len(raw) > 65536:
            return None
        info = json.loads(raw)["marketOverview"]
        title = info["marketStateTitle"]
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 60:
            return None
        return dict(title=title.strip(), source_url=url, response_sha256=sha256(raw).hexdigest(),
                    retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                    source_date=info.get("lastDataDEven"), source_time=info.get("lastDataHEven"))
    except (OSError, HTTPException, ValueError, KeyError, TypeError, RecursionError):
        return None


def annotate(rows, at, previous):
    """Use retrieval time, never an inferred exchange timestamp."""
    if not previous or not same_day(at, previous.retrieved_at):
        return rows
    before = {identity(r): r for r in previous.rows}
    result = []
    for row in rows:
        prior = before.get(identity(row))
        stamp = None
        if prior and (row.get("trade_count") or 0) >= (prior.get("trade_count") or 0):
            stamp = prior.get("price_change_seen")
            if (positive(prior.get("last_price")) and positive(row.get("last_price"))
                    and positive(prior.get("trade_count"))
                    and row["trade_count"] > prior["trade_count"]
                    and positive(prior["last_price"]) != positive(row["last_price"])):
                stamp = at.isoformat()
        result.append({**row, "price_change_seen":stamp})
    return result
