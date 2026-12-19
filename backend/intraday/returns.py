"""Prequential pooled ridge. Fit only after scoring the entire incoming snapshot."""
from math import log1p
from statistics import mean

from .models import ReturnLearner

VERSION = "net-ridge-v1"
MIN_ROWS = 100
MIN_BATCHES = 20
PENALTY = 5.0


def clip(x):
    return min(1., max(-1., x))


def features(row, past, snap, prior):
    code = row["underlying_code"]
    def spot(s):
        return float(s.underlying_observations["rows"][code]["last_price"])
    def imbalance(r):
        b, a = float(r["bid_size"]), float(r["ask_size"])
        return (b-a)/(b+a)
    bid, ask = float(row["bid"]), float(row["ask"])
    old_bid, old_ask = float(past["bid"]), float(past["ask"])
    return [
        1., clip(10*(bid/old_bid-1)), clip(10*((bid+ask)/(old_bid+old_ask)-1)),
        clip(50*(spot(snap)/spot(prior)-1)), clip(20*(ask/bid-1)),
        imbalance(row), (imbalance(row)-imbalance(past))/2,
        clip(log1p(row["trade_count"]-past["trade_count"])/5),
        clip(row["days_remaining_raw"]/60),
    ]


def train(stats, x, actual, snapshot):
    n = len(x)
    if not stats:
        stats.update(rows=0, batches=0, matrix=[[float(i==j)*PENALTY for i in range(n)]
                                               for j in range(n)], target=[0.]*n)
    for i, value in enumerate(x):
        stats["target"][i] += value * clip(actual*5)/5
        for j, other in enumerate(x):
            stats["matrix"][i][j] += value*other
    if stats.get("last") != snapshot:
        stats["batches"] += 1
        stats["last"] = snapshot
    stats["rows"] += 1


def weights(stats):
    if stats.get("rows",0)<MIN_ROWS or stats.get("batches",0)<MIN_BATCHES:
        return None
    # Positive diagonal regularization makes the normal equations positive definite.
    a = [r+[y] for r,y in zip(stats["matrix"],stats["target"])]
    for i in range(len(a)):
        a[i] = [v/a[i][i] for v in a[i]]
        for k in range(len(a)):
            if k != i:
                a[k] = [v-a[k][i]*b for v,b in zip(a[k],a[i])]
    return [r[-1] for r in a]


def begin(snap):
    state, _ = ReturnLearner.objects.select_for_update().get_or_create(name=VERSION)
    if state.last_origin >= snap.pk or state.stats.get("at",0) >= snap.retrieved_at.timestamp():
        return None
    state.last_origin = snap.pk
    state.stats["at"] = snap.retrieved_at.timestamp()
    return state


def freeze(state, side, horizon, x, baseline):
    pool = f"{side}-{horizon}"
    stats = state.stats.get(pool,{})
    if not hasattr(state, "_frozen"):
        state._frozen = {}
    if pool not in state._frozen:
        state._frozen[pool] = weights(stats)
    coef = state._frozen[pool]
    return dict(version=VERSION, pool=pool, x=x, rows=stats.get("rows",0),
                batches=stats.get("batches",0), baseline=baseline,
                estimate=sum(a*b for a,b in zip(coef,x)) if coef else None)


def finish(state, settled):
    for trial in settled:
        record = trial.evidence.get("learner",{})
        actual = trial.outcome.get("net")
        if record.get("version")==VERSION and trial.state=="DONE" and actual is not None:
            train(state.stats.setdefault(record["pool"],{}), record["x"], actual, state.last_origin)
    state.save()


def performance(group):
    tests, signals, missing, unpriced = [], [], 0, 0
    latest = None
    for t in group:
        record = t.evidence.get("learner",{})
        if record.get("version")!=VERSION:
            continue
        if latest is None:
            latest = record
        estimate = record["estimate"]
        if estimate is None or t.state=="OPEN":
            continue
        actual = t.outcome.get("net")
        if actual is None:
            missing += 1
            unpriced += int(estimate>0)
            continue
        tests.append((actual,estimate,record["baseline"]))
        if estimate>0:
            signals.append(actual)
    return dict(version=VERSION, rows=(latest or {}).get("rows",0), batches=(latest or {}).get("batches",0),
                required_rows=MIN_ROWS, required_batches=MIN_BATCHES,
                n=len(tests), missing=missing, selected=len(signals), unpriced=unpriced,
                mae=mean(abs(a-p) for a,p,_ in tests) if tests else None,
                baseline=mean(abs(a-b) for a,_,b in tests) if tests else None,
                all_net=mean(a for a,_,_ in tests) if tests else None,
                mean_net=mean(signals) if signals else None,
                wins=sum(v>0 for v in signals))
