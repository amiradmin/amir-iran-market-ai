"""Synthetic TSETMC payloads for parser tests. These are not market observations."""

from datetime import date
import unittest

from backend.tsetmc import latest_session


class TsetmcSessionTests(unittest.TestCase):
    def setUp(self):
        self.ins_code = "12345678901234567"
        self.today = date(2026, 12, 13)
        self.row = {
            "insCode": self.ins_code,
            "dEven": 20261212,
            "hEven": 93205,
            "qTotTran5J": 100.0,
            "zTotTran": 10,
        }

    def test_selects_latest_traded_prior_session(self):
        rows = [
            {**self.row, "dEven": 20261211},
            {**self.row, "dEven": 20261213},
            {**self.row, "dEven": 20261214},
            self.row,
        ]
        self.assertEqual(latest_session({"closingPriceDaily": rows}, self.ins_code, self.today), {
            "session_date": "2026-12-12",
            "source_time": "09:32:05",
            "volume": 100,
            "trade_count": 10,
        })

    def test_rejects_bad_rows_and_envelopes(self):
        rows = [
            {**self.row, "insCode": "99"},
            {**self.row, "dEven": 20260230},
            {**self.row, "qTotTran5J": float("inf")},
            {**self.row, "qTotTran5J": True},
            {**self.row, "zTotTran": 0},
        ]
        for payload in (None, {"closingPriceDaily": {}}, {"closingPriceDaily": rows}):
            with self.subTest(payload=payload):
                self.assertIsNone(latest_session(payload, self.ins_code, self.today))

    def test_keeps_valid_record_with_unknown_time(self):
        for value in (0, None, 126000):
            payload = {"closingPriceDaily": [{**self.row, "hEven": value}]}
            self.assertIsNone(latest_session(payload, self.ins_code, self.today)["source_time"])
