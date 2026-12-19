"""Synthetic snapshots only."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase
from backend.models import OptionsSnapshot
from .engine import advance, net, report
from .models import Trial


class TrialTests(TestCase):
    def tick(self, minute, bid, trades, **extra):
        instant = datetime(2026, 1, 3, 7, tzinfo=timezone.utc) + timedelta(minutes=minute)
        row = dict(ins_code="2", underlying_code="1", option_type="call",
                   strike_price="90", expiry_raw="fixture", days_remaining_raw=6,
                   expiry_status="REPORTED_UNEXPIRED", bid=str(bid), ask=str(bid+1),
                   bid_size=5, ask_size=5, trade_count=trades, volume=10, last_price=str(bid))
        row.update(extra)
        snap = OptionsSnapshot.objects.create(
            retrieved_at=instant, source_url="https://example.invalid", rejected=0,
            response_sha256=str(minute), rows=[row],
            underlying_observations={"retrieved_at_utc":instant.isoformat(),
                                     "rows":{"1":{"last_price":"100"}}})
        with patch("backend.intraday.engine.timezone.now", return_value=instant):
            advance(snap)
            advance(snap)
        return row

    def setUp(self):
        self.tick(0, 100, 1)
        self.row = self.tick(5, 110, 2)

    def test_prospective(self):
        self.assertEqual(Trial.objects.count(), 3)
        origin = Trial.objects.get(horizon=5)
        self.assertAlmostEqual(origin.evidence["change"], .05)
        self.assertEqual(origin.outcome, {})
        self.tick(6, 112, 3)
        self.tick(10, 114, 4)
        origin.refresh_from_db()
        self.assertEqual(origin.state, "DONE")
        self.assertEqual(origin.outcome["entry"], 113)
        self.assertAlmostEqual(origin.outcome["net"], 114*.999/(113*1.001)-1)
        h = report(self.row)["horizons"][0]
        self.assertEqual(h["paired"], 1)
        self.assertIsNone(h["research"])

    def test_missing_exit(self):
        self.tick(6, 111, 3)
        self.tick(10, 112, 4, bid_size=0)
        h = report(self.row)["horizons"][0]
        self.assertEqual((h["missed"], h["incomplete"], h["mean_net"]), (1, 1, None))

    def test_late_entry(self):
        self.tick(8, 111, 3)
        self.tick(10, 112, 4)
        h = report(self.row)["horizons"][0]
        self.assertEqual((h["n"], h["incomplete"], h["paired"]), (1, 1, 0))

    def test_expired_window(self):
        self.tick(40, 130, 5)
        self.assertEqual(Trial.objects.filter(state="MISSED").count(), 3)
        self.assertLess(net(100, 100), 0)

    def test_flat_trade_counter(self):
        self.tick(10, 111, 2)
        self.assertEqual(Trial.objects.count(), 3)
