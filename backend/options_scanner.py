"""Research-only discovery from market-watch names; not a verified options chain."""
import re
from backend.market_watch import search_text

def discover(rows, symbols, kind="both"):
    results = []
    for row in rows:
        name = row.get("name", "").translate(str.maketrans("يك", "یک"))
        match = re.search(r"اختیار\s*(خرید|فروش)\s*[-–:]?\s*(.*)", name)
        if not match:
            continue
        side = "call" if match[1] == "خرید" else "put"
        if kind != "both" and side != kind:
            continue
        # Exact token match, never infer underlying from a contract symbol prefix.
        tokens = {search_text(token) for token in re.split(r"[\s\-–:()/]+", match[2]) if token}
        matches = [symbol for symbol in symbols if search_text(symbol) in tokens]
        if len(matches) != 1:
            continue
        results.append({**row, "underlying_candidate": matches[0], "option_type_candidate": side,
                        "identity_status": "UNVERIFIED", "decision": "NOT_READY"})
    return sorted(results, key=lambda row: (-(row.get("trade_count") or 0), row["symbol"]))
