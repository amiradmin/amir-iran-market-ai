from __future__ import annotations

from django.urls import path

from backend import trading_views, views, options_views
from backend.intraday.daily_results import daily_results

urlpatterns = [
    path("api/options/results", daily_results),
    path("api/options/scan", options_views.scan),
    path("api/options/health", options_views.collector_health),
    path("api/options/scenario", options_views.scenario),
    path("api/options/forecast-status", options_views.forecast_status),
    path("api/health", views.health),
    path("api/trading/recommendations", trading_views.recommendations),
    path("api/trading/market-scanner", trading_views.market_scanner),
    path("api/trading/signals", trading_views.signal_history),
    path("api/trading/paper-portfolio", trading_views.paper_portfolio),
    path("api/intelligence", views.intelligence),
    path("api/health/db", views.database_health),
    path("api/market/watch", views.market_watch),
    path("api/watchlist", views.watchlist),
    path("api/watchlist/market-data", views.watchlist_market_data),
]
