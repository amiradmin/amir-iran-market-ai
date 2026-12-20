"""Research-only features, past-only voting and fixed-notional paper evaluation."""
from collections import defaultdict
from math import log1p, isfinite
from backend.options_quantitative import black_scholes, implied_volatility

BASE = ("lightgbm", "xgboost", "ridge_classifier", "majority", "drift")
EXTRA = 13


def volatility(history):
    """RMS of adjacent underlying returns in a short lookback, no annualization."""
    sums = defaultdict(float)
    counts = defaultdict(int)
    previous = {}
    for at, rows in history:
        if not isinstance(rows, dict):
            continue
        for code, obs in rows.items():
            try:
                price = float(obs["last_price"])
            except (TypeError, ValueError, KeyError, OverflowError):
                continue
            if price <= 0 or not isfinite(price):
                continue
            if code in previous:
                later, last = previous[code]
                if 30 <= (later-at).total_seconds() <= 90:
                    sums[code] += min(1., abs(last/price-1))**2
                    counts[code] += 1
            previous[code] = (at, price)
    return {code:(sums[code]/n)**.5 for code,n in counts.items() if n >= 3}


def features(row, past, snap, prior, vol=None):
    # The quote sizes proxy pressure; they do not identify individual traders.
    code = row["underlying_code"]
    s, old = (float(x.underlying_observations["rows"][code]["last_price"]) for x in (snap, prior))
    b, a = float(row["bid_size"]), float(row["ask_size"])
    v, p = row.get("volume"), past.get("volume")
    valid = v is not None and p is not None and v >= p
    values = [min(1., log1p(v-p)/15) if valid else 0., float(valid),
              min(1., abs(s/old-1)*50), min(1., log1p(min(b,a))/12), 1.,
              min(1., (vol or 0.)*100), float(vol is not None)]
    # Hypothetical European option, zero carry, midpoint and reported calendar days.
    try:
        strike, t = float(row["strike_price"]), row["days_remaining_raw"]/365
        mid = (float(row["bid"])+float(row["ask"]))/2
        side = row["option_type"]
        iv = implied_volatility(s, strike, t, 0., mid, side)
        if iv is not None:
            g = black_scholes(s, strike, t, 0., iv, side)
            return values + [1., iv/10, g["delta"], min(1., g["gamma"]*s),
                             max(-1., g["theta_per_calendar_day"]/mid),
                             min(1., g["vega_per_volatility_point"]/mid)]
    except (ValueError, KeyError, TypeError, ArithmeticError):
        pass
    return values + [0.]*6


def vector(evidence):
    return evidence["learner"]["x"] + evidence.get("extra_v2", [0.]*EXTRA)


def vote(pred, counts, evidence):
    # Symmetric shrinkage to 1/3 during warmup; vote share is not a probability.
    weights = {k:(counts[k]+10)/(counts["n"]+30) for k in BASE}
    scores = defaultdict(float)
    for k,w in weights.items():
        scores[pred[k]] += w
    winner = max(scores, key=lambda x:(scores[x], x=="flat", x==pred["drift"]))
    share = scores[winner]/sum(weights.values())
    pred["ensemble"] = winner
    estimate = evidence["learner"].get("estimate")
    liquid = (0 < evidence.get("bid",0) <= evidence.get("ask",0) <= evidence.get("bid",0)*1.02
              and evidence.get("depth",0) >= 1)
    eligible = liquid and estimate is not None and isfinite(estimate) and estimate > 0
    picks = [k for k in BASE if eligible and pred[k]=="up"]
    if eligible and winner=="up" and share >= .70 and counts["n"] >= 100:
        picks.append("ensemble")
    pred["_paper"] = dict(weights=weights, history=counts["n"], share=share, picks=picks,
                          decision="PAPER" if "ensemble" in picks else "WAIT")
    return pred


def metrics(events):
    # One unit per entry. Group simultaneous exits before measuring drawdown.
    exits = defaultdict(float)
    gains = losses = 0.
    wins = 0
    for stamp, value in events:
        exits[stamp] += value
        gains += max(0., value)
        losses += max(0., -value)
        wins += int(value>0)
    curve = [0.]
    peak = drawdown = 0.
    for stamp in sorted(exits):
        curve.append(curve[-1]+exits[stamp])
        peak = max(peak, curve[-1])
        drawdown = max(drawdown, peak-curve[-1])
    n = len(events)
    return dict(n=n, win=wins/n if n else None, factor=gains/losses if losses else None,
                expected=curve[-1]/n if n else None, pnl=curve[-1] if n else None,
                drawdown=drawdown if n else None, curve=curve if n else [])
