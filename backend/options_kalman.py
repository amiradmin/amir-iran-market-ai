"""Causal descriptive local-linear Kalman filter on log prices.

Fixed research parameters, not fitted on the evaluated observations.
No future forecasts, probabilities or execution recommendations are published.
"""
from math import log, exp
from zoneinfo import ZoneInfo
from django.core.cache import cache
from django.db import DatabaseError
from backend.decision_store import latest_snapshots
from backend.options_volatility import continuous_observations

VERSION = "local_linear_log_v1"
Q_LEVEL = 0.000025
Q_SLOPE = 0.000001
R = 0.0004
WARMUP = 20

def describe_kalman(bars, today, *, shadow=False):
    suffix = continuous_observations(bars, today)
    result = {"status":"INSUFFICIENT_DATA","decision":"NOT_READY","forecast_status":"NOT_READY",
              "version":VERSION,"continuous_sessions":len(suffix),"last_session":None,
              "trend":None,"slope_fraction":None,"points":[],"retrospective":None,
              "calendar_status":"UNVERIFIED"}
    if len(suffix) < WARMUP+1:
        return result
    level, slope = log(float(suffix[0][1])), 0.
    a,b,d = R,0.,R
    previous = float(suffix[0][1])
    points=[]
    errors=[]; baseline=[]; hits=[]; direction_baseline=[]
    previous_change=0.
    for i,(day,close,_) in enumerate(suffix[1:],1):
        actual=float(close)
        prior=level+slope
        predicted=exp(prior)
        # One-step estimate recorded before observing this session in replay.
        if i>WARMUP:
            errors.append(abs(predicted-actual)/previous)
            baseline.append(abs(previous-actual)/previous)
            realized=actual-previous
            if realized != 0:
                hits.append(int((predicted-previous)*realized>0))
                direction_baseline.append(int(previous_change*realized>0))
        pa,pb,pd=a+2*b+d+Q_LEVEL,b+d,d+Q_SLOPE
        denom=pa+R
        k0,k1=pa/denom,pb/denom
        innovation=log(actual)-prior
        level=prior+k0*innovation
        slope=slope+k1*innovation
        a,b,d=(1-k0)*pa,(1-k0)*pb,pd-k1*pb
        if i>=WARMUP:
            points.append({"session_date":day.isoformat(),"close":actual,"filtered":exp(level)})
        previous_change=actual-previous
        previous=actual
    slope_fraction=exp(slope)-1
    result.update(status="RESEARCH_ONLY",last_session=suffix[-1][0].isoformat(),
                  trend="UP" if slope_fraction>.001 else "DOWN" if slope_fraction<-.001 else "FLAT",
                  slope_fraction=slope_fraction,points=points[-60:])
    if shadow:
        result["shadow_estimates"] = {h: exp(level+h*slope) for h in range(1,6)}
    if errors:
        result["retrospective"]={"samples":len(errors),"mae_fraction":sum(errors)/len(errors),
            "baseline_mae_fraction":sum(baseline)/len(baseline),"direction_samples":len(hits),
            "direction_accuracy":sum(hits)/len(hits) if hits else None,
            "previous_direction_accuracy":sum(direction_baseline)/len(direction_baseline) if direction_baseline else None,
            "status":"REVISED_HISTORY_REPLAY_NOT_PROSPECTIVE"}
    return result

def kalman_by_code(codes,as_of):
    today=as_of.astimezone(ZoneInfo("Asia/Tehran")).date()
    if not codes:
        return {}
    try:
        snapshots=latest_snapshots(list(codes),as_of)
    except DatabaseError:
        snapshots={}
    result={}
    for code in codes:
        snap=snapshots.get(code)
        if snap:
            value=cache.get_or_set(f"options:kalman:{VERSION}:{snap.pk}:{today}",
                                   lambda:describe_kalman(snap.bars,today),120)
            result[code]={**value,"history_snapshot_id":snap.pk,
                          "history_retrieved_at_utc":snap.retrieved_at.isoformat(),
                          "history_response_sha256":snap.response_sha256}
        else:
            result[code]=describe_kalman([],today)
    return result
