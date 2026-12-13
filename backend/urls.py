from __future__ import annotations

from django.urls import path

from backend import views

urlpatterns = [
    path("api/health", views.health),
    path("api/health/db", views.database_health),
    path("api/watchlist", views.watchlist),
    path("api/watchlist/market-data", views.watchlist_market_data),
]
