"""Prospective observation study. No trade signals or order execution."""
from datetime import timedelta
from hashlib import sha256
import json
from statistics import mean, quantiles

from django.db import transaction
from django.utils import timezone

from backend.models import OptionsSnapshot
from backend.options_coverage import identity, issue, same_day, TEHRAN
from backend.options_quality import assess, positive
from .models import Trial
from . import experiment, returns as learner

VERSION = "half-drift-v1"
HORIZONS = (5, 15, 30)
COST = .001  # hypothetical all-in proportional drag per side
GRACE = timedelta(seconds=90)


def key(row):
    return sha256(json.dumps(identity(row)).encode()).hexdigest()


def eligible(row, snap):
    if issue(row, snap.underlying_observations, snap.retrieved_at):
        return False
    q = assess(row, "OBSERVED")
    return (q["last_trade_price"] is not None and q["spread_fraction"] <= .05
            and (row.get("days_remaining_raw") or 0) > 0)


def net(entry, exit_bid):
    return exit_bid * (1 - COST) / (entry * (1 + COST)) - 1


def update(trial, snap, row):
    t = snap.retrieved_at
    if t <= trial.created:
        return
    out = trial.outcome
    origin = trial.evidence
    new_entry = "entry_id" not in out
    if new_entry:
        ask = positive(row.get("ask")) if row else None
        fill = (t <= trial.created + GRACE and same_day(t, trial.created) and ask
                and positive(row.get("ask_size")) and positive(row.get("bid"))
                and positive(row["bid"]) <= ask and snap.response_sha256 != origin["hash"])
        out.update(entry_id=snap.pk, entry=float(ask) if fill else None)
    if t < trial.due:
        return new_entry
    out["exit_id"] = snap.pk
    out["recorded"] = timezone.now().timestamp()
    bid = positive(row.get("bid")) if row else None
    if (t > trial.due + GRACE or not same_day(t, trial.created) or not bid
            or not positive(row.get("bid_size")) or snap.response_sha256 == origin["hash"]
            or (positive(row.get("ask")) and bid > positive(row["ask"]))):
        trial.state = "MISSED"
    else:
        trial.state = "DONE"
        actual = float(bid) / origin["bid"] - 1
        out.update(actual=actual, error=abs(actual - origin["change"]), baseline=abs(actual),
                   net=net(out["entry"], float(bid)) if out["entry"] else None)
    return True


@transaction.atomic
def advance(snap):
    now = timezone.now()
    if not timedelta(0) <= now - snap.retrieved_at <= GRACE:
        return
    state = learner.begin(snap)
    if state is None:
        return
    cycle = dict(snapshot_id=snap.pk, retrieved=snap.retrieved_at.isoformat(),
                 contracts=len(snap.rows), forecasts=0, net_estimates=0,
                 active=0, completed=0, reason="WARMUP")
    state.stats["cycle"] = cycle
    current = {key(r): r for r in snap.rows}
    busy = set()
    changed = []
    settled = []
    for trial in Trial.objects.select_for_update().filter(version=VERSION, state="OPEN"):
        if update(trial, snap, current.get(trial.contract)):
            settled.append(trial)
        if trial.state == "OPEN":
            busy.add((trial.contract, trial.horizon))
    Trial.objects.bulk_update(settled, ["outcome", "state"], batch_size=100)
    cycle.update(active=len(busy), completed=sum(t.state == "DONE" for t in settled))
    target = snap.retrieved_at - timedelta(minutes=5)
    prior = OptionsSnapshot.objects.filter(retrieved_at__range=(target-GRACE, target)).first()
    if not prior or not same_day(target, snap.retrieved_at) or not same_day(prior.retrieved_at, snap.retrieved_at):
        learner.finish(state, settled)
        return cycle
    cycle["reason"] = "NO_BASE" if not snap.underlying_observations.get("rows") else "NO_ACTIVITY"
    previous = {key(r): r for r in prior.rows}
    recent = OptionsSnapshot.objects.filter(
        retrieved_at__range=(snap.retrieved_at-timedelta(minutes=10), snap.retrieved_at)
    ).order_by("-retrieved_at").values_list("retrieved_at", "underlying_observations__rows")[:11]
    vol = experiment.volatility(recent)
    for contract, row in current.items():
        past = previous.get(contract)
        if not past or not eligible(row, snap) or not eligible(past, prior):
            continue
        if row["trade_count"] <= past["trade_count"]:
            continue
        cycle["reason"] = "TRACKING"
        bid = float(row["bid"])
        change = .5 * (bid / float(past["bid"]) - 1)
        evidence = dict(previous=prior.pk, hash=snap.response_sha256, bid=bid,
                        ask=float(row["ask"]), change=change, cost=COST,
                        test_entry=net(float(row["ask"]), bid*(1+change)) > 0)
        x = learner.features(row, past, snap, prior)
        evidence.update(extra_v2=experiment.features(row, past, snap, prior, vol.get(row["underlying_code"])),
                        depth=min(float(row["bid_size"]), float(row["ask_size"])))
        flat = net(float(row["ask"]), bid)
        for h in HORIZONS:
            if (contract, h) not in busy:
                changed.append(Trial(contract=contract, version=VERSION, origin=snap.pk,
                                     horizon=h, evidence={**evidence, "learner": learner.freeze(
                                         state, row["option_type"], h, x, flat)}, created=now,
                                     due=now+timedelta(minutes=h)))
    Trial.objects.bulk_create(changed, ignore_conflicts=True, batch_size=200)
    cycle.update(forecasts=len(changed), active=len(busy)+len(changed),
                 net_estimates=sum(t.evidence["learner"]["estimate"] is not None for t in changed))
    cycle["reason"] = "FORECAST" if changed else "TRACKING" if busy else cycle["reason"]
    learner.finish(state, settled)
    return cycle


def replay(group):
    """Expanding-window ridge with a fixed penalty, compared on identical rows."""
    train = sorted((t for t in group if t.state == "DONE" and "recorded" in t.outcome),
                   key=lambda t: t.outcome["recorded"])
    i = 0
    xx, xy = .01, 0.
    errors, drift, flat, trades = [], [], [], []
    missing = 0
    for t in sorted(group, key=lambda x: x.created):
        if t.state == "OPEN":
            continue
        while i < len(train) and train[i].outcome["recorded"] < t.created.timestamp():
            old = train[i]
            x = old.evidence["change"] * 2
            xx += x*x
            xy += x*old.outcome["actual"]
            i += 1
        if i < 20:
            continue
        ev = t.evidence
        forecast = 2*ev["change"]*xy/xx
        if t.state == "DONE":
            errors.append(abs(t.outcome["actual"]-forecast))
            drift.append(t.outcome["error"])
            flat.append(t.outcome["baseline"])
        if net(ev["ask"], ev["bid"]*(1+forecast)) > 0:
            if t.outcome.get("net") is None:
                missing += 1
            else:
                trades.append(t.outcome["net"])
    return dict(n=len(errors), ridge=mean(errors) if errors else None,
                drift=mean(drift) if drift else None, flat=mean(flat) if flat else None,
                paired=len(trades), missing=missing, mean_net=mean(trades) if trades else None)


def scenario(row, trials):
    """Observed endpoint quartiles, never an optimized or executable bracket."""
    group = [t for t in trials if t.horizon == 15 and t.state != "OPEN"]
    if len(group) < 30 or any(t.state != "DONE" for t in group):
        return None
    if len({t.created.astimezone(TEHRAN).date() for t in group}) < 5:
        return None
    if row.get("coverage_issue", True) is not None or not positive(row.get("ask")):
        return None
    bid, ask = float(row["bid"]), float(row["ask"])
    low, _, high = quantiles([t.outcome["actual"] for t in group], n=4, method="inclusive")
    stop, target = bid*(1+low), bid*(1+high)
    if not (0 < stop < bid <= ask and net(ask, target) > 0):
        return None
    return dict(entry=ask, target=target, stop=stop, n=len(group))


def metrics(trials, horizon):
    group = [t for t in trials if t.horizon == horizon]
    done = [t for t in group if t.state == "DONE"]
    missed = sum(t.state == "MISSED" for t in group)
    candidates = [t for t in group if t.evidence["test_entry"] and t.state != "OPEN"]
    returns = [t.outcome["net"] for t in candidates if t.outcome.get("net") is not None]
    error = mean(t.outcome["error"] for t in done) if done else None
    baseline = mean(t.outcome["baseline"] for t in done) if done else None
    days = len({t.created.astimezone(TEHRAN).date() for t in done})
    pending = next((t for t in group if t.state == "OPEN"), None)
    show = (len(done) >= 30 and days >= 5 and missed <= len(done)/5
            and error < baseline and pending and pending.created <= timezone.now() < pending.due)
    return dict(net_model=learner.performance(group), training=sum('recorded' in t.outcome for t in done), comparison=replay(group), minutes=horizon, n=len(done), days=days, missed=missed,
                pending=bool(pending), error=error, baseline=baseline,
                research=dict(change=pending.evidence["change"], bid=pending.evidence["bid"],
                              due=pending.due.isoformat()) if show else None,
                paired=len(returns), incomplete=len(candidates)-len(returns),
                mean_net=mean(returns) if returns else None)


def report(row):
    trials = list(Trial.objects.filter(contract=key(row), version=VERSION).order_by("-created")[:3000])
    return dict(version=VERSION, decision="NOT_READY", cost=COST, scenario=scenario(row, trials),
                horizons=[metrics(trials, h) for h in HORIZONS])
