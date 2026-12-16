"""Descriptive annualized volatility; no verified calendar or live model input."""
from datetime import date
from decimal import Decimal, InvalidOperation
from math import log, sqrt, isfinite
from statistics import stdev
from zoneinfo import ZoneInfo
from django.core.cache import cache
from django.db import DatabaseError
from backend.decision_store import latest_snapshots

ANNUAL_SESSIONS = 252
EWMA_LAMBDA = .94

def continuous_observations(bars, today):
    suffix = []
    for row in reversed(bars):
        try:
            day = date.fromisoformat(row["session_date"])
            close = Decimal(row["close"])
            if day >= today or not close.is_finite() or close <= 0:
                break
            if suffix:
                next_day,next_close,next_reference = suffix[-1]
                if day >= next_day or next_reference != close:
                    break
            ref = Decimal(row["previous_close_reference"]) if row.get("previous_close_reference") else None
            suffix.append((day,close,ref))
        except (KeyError,ValueError,TypeError,InvalidOperation):
            break
    suffix.reverse()
    return suffix

def describe(bars, today):
    result = {"hv10":None,"hv20":None,"hv60":None,"ewma":None,
              "continuous_sessions":0,"last_session":None,"status":"INSUFFICIENT_DATA",
              "annual_sessions_assumption":ANNUAL_SESSIONS,"calendar_status":"UNVERIFIED",
              "model_input_status":"NOT_READY"}
    suffix = continuous_observations(bars, today)
    if not suffix:
        return result
    result.update(continuous_sessions=len(suffix),last_session=suffix[-1][0].isoformat())
    returns = [log(float(b[1]/a[1])) for a,b in zip(suffix,suffix[1:])]
    if not all(isfinite(x) for x in returns):
        return result
    for n in (10,20,60):
        if len(returns)>=n:
            result[f"hv{n}"]=stdev(returns[-n:])*sqrt(ANNUAL_SESSIONS)
    if len(returns)>=20:
        variance=sum(x*x for x in returns[:20])/20
        for x in returns[20:]:
            variance=EWMA_LAMBDA*variance+(1-EWMA_LAMBDA)*x*x
        result["ewma"]=sqrt(variance*ANNUAL_SESSIONS)
    if result["hv10"] is not None:
        result["status"]="RESEARCH_ONLY"
    return result

def volatility_by_code(codes, as_of):
    today=as_of.astimezone(ZoneInfo("Asia/Tehran")).date()
    if not codes:
        return {}
    try:
        snapshots=latest_snapshots(list(codes),as_of)
    except DatabaseError:
        snapshots={}
    output={}
    for code in codes:
        snapshot=snapshots.get(code)
        if snapshot:
            key=f"options:hv:v1:{snapshot.pk}:{today}"
            result=cache.get_or_set(key,lambda:describe(snapshot.bars,today),120)
            output[code]={**result,"history_snapshot_id":snapshot.pk,
                          "history_retrieved_at_utc":snapshot.retrieved_at.isoformat(),
                          "history_source_url":snapshot.source_url,
                          "history_response_sha256":snapshot.response_sha256}
        else:
            output[code]=describe([],today)
    return output
