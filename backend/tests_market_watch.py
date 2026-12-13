"""Market-wide feed tests. Rows and prices are synthetic."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from backend.market_watch import Snapshot, market_snapshot, normalize_market_rows, page_snapshot


def synthetic_row(code="12345678901234567", **changes):
    return {"insCode": code, "lva": "عيار آزمايشي", "lvc": "نماد آزمايشي", "flow": 1,
            "qtj": 10, "ztt": 2, "pcl": 102, "pdv": 105, "py": 100, "dEven": 0, "hEven": 93105} | changes


class MarketWatchTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_normalization_keeps_string_identity_and_explicit_missing_values(self):
        rows = normalize_market_rows([
            synthetic_row(), synthetic_row(), synthetic_row(123),
            synthetic_row("42", ztt=0, qtj=0, hEven=126060),
        ])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["ins_code"], "12345678901234567")
        self.assertEqual(rows[0]["symbol"], "عیار آزمایشی")
        self.assertEqual(rows[0]["source_time"], "09:31:05")
        self.assertIsNone(rows[0]["source_date"])
        self.assertAlmostEqual(rows[0]["last_change"], 0.05)
        self.assertIsNone(rows[1]["last_price"])
        self.assertIsNone(rows[1]["source_time"])
        self.assertEqual(rows[1]["volume"], 0)

    def test_search_filter_and_pagination(self):
        rows = normalize_market_rows([synthetic_row(str(index), ztt=index) for index in range(60)]
                                     + [synthetic_row("60", flow=2)])
        snapshot = Snapshot(rows, datetime.now(timezone.utc), "0" * 64, 61)
        result = page_snapshot(snapshot, query="عیار آزمایشی", flow=1, sort="trades", page=2)
        self.assertEqual(result["matched"], 60)
        self.assertEqual(result["rows"][0]["trade_count"], 9)
        self.assertEqual(result["flows"], [1, 2])

    def test_stale_snapshot_is_labeled_and_expired_data_is_not_served(self):
        rows = normalize_market_rows([synthetic_row()])
        stale = Snapshot(rows, datetime.now(timezone.utc) - timedelta(minutes=2), "0" * 64, 1)
        cache.set("tsetmc:market-watch:snapshot", stale, 60)
        with patch("backend.market_watch._download", return_value=None) as download:
            self.assertEqual(market_snapshot(), (stale, "STALE"))
            self.assertEqual(market_snapshot(), (stale, "STALE"))
            download.assert_called_once()
            expired = Snapshot(rows, datetime.now(timezone.utc) - timedelta(minutes=16), "0" * 64, 1)
            cache.set("tsetmc:market-watch:snapshot", expired, 60)
            self.assertEqual(market_snapshot(), (None, "UNAVAILABLE"))
