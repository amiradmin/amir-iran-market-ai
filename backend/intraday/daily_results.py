"""Read-only report by forecast creation day, independent of live quote freshness."""
from datetime import date, datetime, timedelta

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from . import engine, shadow
from .models import Trial


def summarize(rows):
    groups = {}
    for horizon, state, predicted, actual, candidate, net in rows:
        g = groups.setdefault(horizon, dict(minutes=horizon, total=0, pending=0,
            missing=0, evaluated=0, correct=0, trades=0, net_sum=0))
        g["total"] += 1
        if state == "OPEN":
            g["pending"] += 1
        elif state != "DONE" or actual is None or predicted is None:
            g["missing"] += 1
        else:
            g["evaluated"] += 1
            g["correct"] += int(shadow.direction(predicted) == shadow.direction(actual))
            if candidate and net is not None:
                g["trades"] += 1
                g["net_sum"] += net
    for g in groups.values():
        total = g.pop("net_sum")
        g["mean_net"] = total / g["trades"] if g["trades"] else None
    return [groups[h] for h in sorted(groups)]


@require_GET
@never_cache
def daily_results(request):
    trials = Trial.objects.filter(version=engine.VERSION)
    dates = [d.date() for d in trials.datetimes("created", "day", order="DESC", tzinfo=engine.TEHRAN)[:30]]
    try:
        day = date.fromisoformat(request.GET["day"]) if "day" in request.GET else next(iter(dates), None)
    except ValueError:
        return JsonResponse({"error": "INVALID_DAY"}, status=400)
    if day not in dates:
        return JsonResponse(dict(dates=dates, day=None, horizons=[], pools={}))
    start = datetime.combine(day, datetime.min.time(), tzinfo=engine.TEHRAN)
    end = start + timedelta(days=1)
    rows = trials.filter(created__gte=start, created__lt=end).values_list(
        "horizon", "state", "evidence__change", "outcome__actual",
        "evidence__test_entry", "outcome__net")
    return JsonResponse(dict(dates=dates, day=day, horizons=summarize(rows.iterator()),
                             pools=shadow.report(start=start, end=end)["pools"]))
