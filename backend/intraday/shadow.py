"""Research only. Predict the sign of the trial's bid change, including flat bids."""
from collections import Counter, defaultdict
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import engine, returns, experiment
from .models import DirectionShadow, Trial

LEGACY = "bid-direction-v1"
VERSION = "bid-direction-v2"
LABELS = ("down", "flat", "up")
MODELS = experiment.BASE + ("ensemble",)
MAX_HISTORY = 18000
MAX_DELAY = timedelta(seconds=45)


def direction(value):
    return int(value >= 0) + int(value > 0)


def fit_predict(history, current):
    # Native APIs avoid a scikit-learn dependency. Limit each fit to one CPU thread.
    import lightgbm as lgb
    import numpy as np
    import xgboost as xgb

    x = np.asarray([row[0] for row in history], dtype=np.float32)
    y = np.asarray([row[1] for row in history], dtype=np.int32)
    test = np.asarray(current, dtype=np.float32)
    light = lgb.train(dict(objective="multiclass", num_class=3, num_leaves=7,
                           learning_rate=.07, num_threads=1, seed=42, verbosity=-1,
                           deterministic=True, force_col_wise=True),
                      lgb.Dataset(x, label=y), num_boost_round=40)
    boost = xgb.train(dict(objective="multi:softprob", num_class=3, max_depth=3,
                           eta=.07, nthread=1, seed=42, tree_method="hist"),
                      xgb.DMatrix(x, label=y, nthread=1), num_boost_round=40)
    # A separate three-class ridge benchmark, never the existing net-return model.
    weights = np.linalg.solve(x.T @ x + returns.PENALTY * np.eye(x.shape[1]),
                              x.T @ np.eye(3)[y])
    return zip(light.predict(test, num_threads=1).argmax(axis=1),
               boost.inplace_predict(test).argmax(axis=1),
               (test @ weights).argmax(axis=1),
               [np.bincount(y).argmax()] * len(test), strict=True)


def training_sets(cutoff, origin, pools):
    data = defaultdict(list)
    batches = defaultdict(set)
    rows = (Trial.objects.filter(version=engine.VERSION, state="DONE",
                                 origin__lt=origin, due__lt=cutoff)
            .order_by("-id").values_list("evidence", "outcome")[:MAX_HISTORY])
    for evidence, outcome in rows.iterator(chunk_size=500):
        record = evidence.get("learner", {})
        pool = record.get("pool")
        if (pool not in pools or record.get("version") != returns.VERSION
                or outcome.get("actual") is None or outcome.get("exit_id", origin) >= origin
                or outcome.get("recorded", float("inf")) >= cutoff.timestamp()):
            continue
        data[pool].append((experiment.vector(evidence), direction(outcome["actual"])))
        batches[pool].add(outcome["exit_id"])
    return data, batches


def score_history(cutoff, origin):
    counts = defaultdict(Counter)
    rows = (DirectionShadow.objects.filter(version=VERSION, trial__version=engine.VERSION,
            trial__state="DONE", trial__origin__lt=origin, trial__due__lt=cutoff)
            .order_by("-id").values_list("trial__evidence__learner__pool", "trial__outcome",
                                        "predicted_at", "predictions")[:MAX_HISTORY])
    for pool, out, at, pred in rows.iterator(chunk_size=500):
        if (out.get("actual") is None or out.get("exit_id", origin) >= origin
                or not at.timestamp() < out.get("recorded", 0) < cutoff.timestamp()):
            continue
        label = LABELS[direction(out["actual"])]
        counts[pool]["n"] += 1
        for model in experiment.BASE:
            counts[pool][model] += int(pred[model] == label)
    return counts


def predict(origin):
    groups = defaultdict(list)
    pending = Trial.objects.filter(version=engine.VERSION, origin=origin, state="OPEN")
    for trial in pending.exclude(directionshadow__version=VERSION):
        record = trial.evidence.get("learner", {})
        if record.get("version") == returns.VERSION:
            groups[record["pool"]].append(trial)
    if not groups:
        return 0
    cutoff = min(t.created for group in groups.values() for t in group)
    if not timedelta() <= timezone.now() - cutoff < MAX_DELAY:
        return 0
    data, batches = training_sets(cutoff, origin, groups)
    scores = score_history(cutoff, origin)
    forecasts = {}
    for pool, group in groups.items():
        history = data[pool]
        if (len(history) < returns.MIN_ROWS or len(batches[pool]) < returns.MIN_BATCHES
                or len({y for _, y in history}) < 2):
            continue
        outputs = fit_predict(history, [experiment.vector(t.evidence) for t in group])
        for trial, output in zip(group, outputs, strict=True):
            values = (*output, direction(trial.evidence["change"]))
            predictions = dict(zip(experiment.BASE, [LABELS[i] for i in values], strict=True))
            forecasts[trial.pk] = DirectionShadow(
                trial_id=trial.pk, version=VERSION, training_rows=len(history),
                training_batches=len(batches[pool]),
                predictions=experiment.vote(predictions, scores[pool], trial.evidence))
    if not forecasts:
        return 0
    # Never hold locks during training. Skip rows touched by the live evaluator.
    with transaction.atomic():
        locked = list(pending.select_for_update(skip_locked=True).filter(pk__in=forecasts))
        now = timezone.now()
        if now - cutoff >= MAX_DELAY:
            return 0
        ready = []
        for trial in locked:
            if trial.outcome or now >= trial.due:
                continue
            item = forecasts[trial.pk]
            item.predicted_at = now
            ready.append(item)
        DirectionShadow.objects.bulk_create(ready, ignore_conflicts=True)
    return len(ready)


def report(contract=None, *, start=None, end=None):
    rows = DirectionShadow.objects.filter(version__in=(LEGACY, VERSION)).select_related("trial")
    if start is not None and end is not None:
        rows = rows.filter(trial__created__gte=start, trial__created__lt=end, trial__version=engine.VERSION)
    if contract:
        rows = rows.filter(trial__contract=contract)
    result = {}
    events = defaultdict(list)
    for item in rows.iterator(chunk_size=500):
        trial = item.trial
        pool = trial.evidence["learner"]["pool"]
        legacy = item.version == LEGACY
        if legacy:
            pool += "-v1"
        group = result.setdefault(pool, dict(pending=0, missing=0, evaluated=0, legacy=legacy, wait=0,
            models={name: dict(correct=0, wrong=0, accuracy=None, selected=0)
                    for name in (experiment.BASE if legacy else MODELS)}))
        paper = item.predictions.get("_paper", {})
        group["wait"] += int(paper.get("decision") == "WAIT")
        for model in paper.get("picks", []):
            group["models"][model]["selected"] += 1
        if trial.state == "OPEN":
            group["pending"] += 1
            continue
        if (trial.state != "DONE" or trial.outcome.get("actual") is None
                or item.predicted_at.timestamp() >= trial.outcome.get("recorded", 0)):
            group["missing"] += 1
            continue
        label = LABELS[direction(trial.outcome["actual"])]
        group["evaluated"] += 1
        for name, stats in group["models"].items():
            if (name in paper.get("picks", []) and trial.outcome.get("net") is not None
                    and trial.outcome.get("exit_id") is not None):
                events[pool,name].append((trial.outcome["exit_id"], trial.outcome["net"]))
            stats["correct" if item.predictions[name] == label else "wrong"] += 1
            stats["accuracy"] = stats["correct"] / group["evaluated"]
    for pool, group in result.items():
        if not group["legacy"]:
            for name, stats in group["models"].items():
                stats["paper"] = experiment.metrics(events[pool, name])
    return dict(version=VERSION, target="bid_change_sign", pools=result,
                status="OBSERVED" if any(g["evaluated"] for g in result.values())
                else "INSUFFICIENT_DATA")
