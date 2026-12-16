"""European Black-Scholes scenario math; never a live execution recommendation."""
from math import erf, exp, log, pi, sqrt, isfinite

def cdf(x):
    return (1 + erf(x / sqrt(2))) / 2

def pdf(x):
    return exp(-x*x/2) / sqrt(2*pi)

def black_scholes(spot, strike, years, rate, volatility, side, dividend=0.0):
    inputs = (spot, strike, years, rate, volatility, dividend)
    if not all(isinstance(x, (int,float)) and not isinstance(x,bool) and isfinite(x) for x in inputs):
        raise ValueError("Finite numerical inputs required")
    if not (spot > 0 and strike > 0 and 0 < years <= 20 and 0 < volatility <= 10 and abs(rate) <= 2 and abs(dividend) <= 2 and side in ("call","put")):
        raise ValueError("Inputs outside supported scenario domain")
    root = sqrt(years)
    d1 = (log(spot/strike)+(rate-dividend+volatility**2/2)*years)/(volatility*root)
    d2 = d1-volatility*root
    dq, dr = exp(-dividend*years), exp(-rate*years)
    common_theta = -spot*dq*pdf(d1)*volatility/(2*root)
    if side == "call":
        price = spot*dq*cdf(d1)-strike*dr*cdf(d2)
        delta = dq*cdf(d1)
        theta = common_theta-rate*strike*dr*cdf(d2)+dividend*spot*dq*cdf(d1)
    else:
        price = strike*dr*cdf(-d2)-spot*dq*cdf(-d1)
        delta = -dq*cdf(-d1)
        theta = common_theta+rate*strike*dr*cdf(-d2)-dividend*spot*dq*cdf(-d1)
    return {"price":max(0.0,price), "delta":delta, "gamma":dq*pdf(d1)/(spot*volatility*root),
            "theta_per_calendar_day":theta/365, "vega_per_volatility_point":spot*dq*pdf(d1)*root/100}

def implied_volatility(spot,strike,years,rate,premium,side,dividend=0.0):
    if not isinstance(premium,(int,float)) or not isfinite(premium) or premium <= 0:
        return None
    lo, hi = 1e-6, 10.0
    low = black_scholes(spot,strike,years,rate,lo,side,dividend)["price"]
    high = black_scholes(spot,strike,years,rate,hi,side,dividend)["price"]
    if not low < premium < high:
        return None
    for _ in range(90):
        mid = (lo+hi)/2
        if black_scholes(spot,strike,years,rate,mid,side,dividend)["price"] < premium:
            lo = mid
        else:
            hi = mid
    return (lo+hi)/2

def research_context(row, observations):
    underlying = observations.get("rows", {}).get(row["underlying_code"])
    return {"status":"NOT_READY", "underlying_observation":underlying,
            "underlying_retrieved_at_utc":observations.get("retrieved_at_utc"),
            "underlying_source_url":observations.get("source_url"),
            "underlying_response_sha256":observations.get("response_sha256"),
            "moneyness":None, "theoretical_price":None, "greeks":None, "implied_volatility":None,
            "reason":"UNIT_EXPIRY_SESSION_AND_MODEL_INPUTS_UNVERIFIED"}
