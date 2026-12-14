"""Fund research profiles; never infer NAV or execution readiness from daily prices."""
from __future__ import annotations

PROFILES = {
    "عیار": ("gold", ("nav", "domestic_gold", "exchange_rates")),
    "اطلس": ("equity", ("nav", "equity_benchmark")),
    "آوند": ("fixed_income", ("nav", "yield_context", "distributions")),
    "توان": ("leveraged", ("nav", "equity_benchmark", "leverage_terms")),
    "آرام": ("index", ("nav", "benchmark", "tracking_difference")),
    "همسنگ": ("index", ("nav", "equal_weight_benchmark", "tracking_difference")),
    "استیل": ("sector", ("nav", "sector_benchmark", "holdings")),
    "خودران": ("sector", ("nav", "sector_benchmark", "holdings")),
    "سیمانو": ("sector", ("nav", "sector_benchmark", "holdings")),
    "معدن": ("sector", ("nav", "sector_benchmark", "holdings")),
    "دارونو": ("sector", ("nav", "sector_benchmark", "holdings")),
    "اکتان": ("sector", ("nav", "sector_benchmark", "holdings")),
    "نیرونو": ("sector", ("nav", "sector_benchmark", "holdings")),
}


def fund_research(symbol: str, instrument: dict, coverage: dict) -> dict | None:
    profile = PROFILES.get(symbol)
    if profile is None:
        return None
    kind, required = profile
    features = coverage.get("features", {})
    mapped = bool(instrument.get("ins_code"))
    verified = bool(instrument.get("classification"))
    missing = list(required)
    if not mapped:
        missing.append("instrument_identity")
    if not verified:
        missing.append("classification")
    if coverage.get("reference_continuous_sessions", 0) < 34:
        missing.append("technical_history")
    return {
        "profile": kind,
        "profile_status": "VERIFIED_CLASSIFICATION" if verified else "RESEARCH_PROFILE_ONLY",
        "identity_status": "MAPPED" if mapped else "UNMAPPED",
        "technical_status": "AVAILABLE" if coverage.get("reference_continuous_sessions", 0) >= 34 else "INSUFFICIENT_DATA",
        "technical": features,
        "nav": None,
        "nav_premium": None,
        "benchmark_return": None,
        "missing_inputs": missing,
        "readiness": "NOT_READY",
        "research_score": None,
        "observation_session": coverage.get("last_session"),
    }
