"""Synthetic fixtures only."""
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from backend.options_coverage import audit, issue


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.at = datetime(2026, 1, 3, 7, tzinfo=timezone.utc)
        self.row = dict(ins_code="2", underlying_code="1", option_type="call",
                        bid="99", ask="101", bid_size=1, ask_size=2, strike_price="20",
                        expiry_status="REPORTED_UNEXPIRED", expiry_raw="synthetic")
        self.source = dict(retrieved_at_utc=self.at.isoformat(), response_sha256="a",
                           underlying_observations=self.base(self.at))

    def base(self, at):
        return {"retrieved_at_utc": at.isoformat(), "rows": {"1": {"last_price": "10"}}}

    def run_audit(self, lookup, **changes):
        args = dict(rows=[self.row], source=self.source, status="OBSERVED", now=self.at, lookup=lookup)
        return audit(**{**args, **changes})

    def test_bad_rows(self):
        for reason, changes in [("QUOTE", dict(ask=0)), ("QUOTE", dict(bid=102)),
                                ("SIZE", dict(bid_size=-1)), ("EXPIRY", dict(expiry_raw=None)),
                                ("BASE", dict(underlying_code="3"))]:
            result = self.run_audit(self.fail, rows=[{**self.row, **changes}])
            self.assertEqual(result["counts"], {reason: 1})

    def test_bad_clock(self):
        for seconds in (-1, 121):
            result = self.run_audit(self.fail, now=self.at + timedelta(seconds=seconds))
            self.assertEqual(result["reason"], "CLOCK_OR_AGE")

    def test_base_skew(self):
        for seconds in (-91, 91):
            self.assertEqual(issue(self.row, self.base(self.at + timedelta(seconds=seconds)), self.at), "BASE")

    def test_pairs(self):
        def lookup(start, end):
            self.assertEqual(end-start, timedelta(seconds=90))
            minutes = (self.at-end).total_seconds()/60
            if minutes == 30:
                return None
            row = self.row if minutes == 5 else {**self.row, "expiry_raw": "different"}
            return SimpleNamespace(rows=[row], pk=1, retrieved_at=end,
                                   underlying_observations=self.base(end), response_sha256="a")
        report = self.run_audit(lookup)
        self.assertEqual([w["pairs"] for w in report["windows"]], [1, 0, 0])
        self.assertTrue(report["windows"][0]["repeated_payload"])
        self.assertIsNone(report["windows"][2]["snapshot_id"])
        self.assertEqual(report["decision"], "NOT_READY")

    def test_midnight_tehran(self):
        self.at = self.at.replace(hour=20, minute=31)
        self.source.update(retrieved_at_utc=self.at.isoformat(), underlying_observations=self.base(self.at))
        report = self.run_audit(lambda start, end: SimpleNamespace(retrieved_at=end))
        self.assertEqual(report["status"], "INSUFFICIENT_DATA")

    def test_stale(self):
        self.assertEqual(self.run_audit(self.fail, status="STALE")["usable"], 0)
