"""Cross-source observations only, isolated from trading and training."""
from datetime import datetime, timezone
from http.client import HTTPException
import json
import os
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

from backend.options_quality import positive


def norm(value):
    table = str.maketrans("يك۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","یک01234567890123456789")
    return "".join(str(value or "").translate(table).replace("\u200c","").split())


def compare(row, chain, expiry):
    if chain.get("status") != "OK":
        return {"status":"PENDING" if chain.get("status")=="PENDING" else "UPSTREAM_UNAVAILABLE"}
    stamp = datetime.fromisoformat(chain["received"])
    if not 0 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= 300:
        return {"status":"EXPIRED"}
    side = {"call":"اختیار خرید", "put":"اختیار فروش"}[row["option_type"]]
    matches = [r for r in chain["options"] if
               norm(r.get("underlying")) == norm(row["underlying"])
               and norm(r.get("name")) == norm(row["symbol"])
               and norm(r.get("side")) == norm(side) and r.get("expiry") == expiry
               and positive(r.get("strike")) == positive(row["strike_price"])
               and positive(r.get("contract_size")) == positive(row["contract_size"])]
    if len(matches) != 1 or chain["matching"] > len(chain["options"]):
        return {"status":"UNVERIFIED_MATCH"}
    other = positive(matches[0].get("last"))
    primary = positive(row.get("quality",{}).get("last_trade_price"))
    return dict(status="MATCHED", received=chain["received"], sha256=chain["sha256"],
                isin=matches[0].get("isin"), agah_last=str(other) if other else None,
                primary_last=str(primary) if primary else None,
                same_number=primary==other if primary and other else None)


def crosscheck(row):
    if os.getenv("BROKER_MCP_ENABLED") != "1":
        return {"status":"DISABLED"}
    try:
        raw = row["expiry_raw"]
        if not raw or len(raw)!=8 or not raw.startswith("20") or not positive(row["strike_price"]) or not positive(row["contract_size"]):
            return {"status":"UNVERIFIED_MATCH"}
        expiry = datetime.strptime(raw,"%Y%m%d").date().isoformat()
        params = urlencode(dict(symbol=row["underlying"], side=row["option_type"], expiry=expiry))
        with build_opener(ProxyHandler({})).open("http://broker-mcp:8090/chain?"+params, timeout=.45) as response:
            payload = json.loads(response.read(256*1024))
        return compare(row, payload, expiry)
    except (HTTPException,OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
        return {"status":"OFFLINE"}
