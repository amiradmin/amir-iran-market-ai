"""Synthetic sessions for validating OHLCV extraction and causal observations."""

from datetime import date
import unittest

from backend.intelligence import summarize_history
from backend.tsetmc import historical_bars


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.ins_code = "12345678901234567"
        self.today = date(2026, 12, 13)
        self.row = {
            "insCode": self.ins_code, "dEven": 20261212, "hEven": 93205,
            "qTotTran5J": 100, "zTotTran": 10, "priceFirst": 100, "priceMin": 90,
            "priceMax": 110, "pClosing": 105, "pDrCotVal": 109, "priceYesterday": 100,
        }

    def bars(self, *rows):
        return historical_bars({"closingPriceDaily": list(rows)}, self.ins_code, self.today)

    def test_extracts_provider_close_and_excludes_current_invalid_and_duplicate_dates(self):
        bars = self.bars(
            {**self.row, "dEven": 20261213},
            {**self.row, "dEven": 20261211, "priceMax": 89},
            {**self.row, "dEven": 20261210},
            {**self.row, "dEven": 20261210, "pClosing": 103},
            self.row,
        )
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0]["close"], "105")
        self.assertEqual(bars[0]["source_time_raw"], 93205)

    def test_volume_average_excludes_current_and_price_uses_compatible_reference(self):
        prior = [{**self.row, "dEven": day, "pClosing": 100} for day in range(20261207, 20261212)]
        insights = summarize_history(self.bars(*prior, {**self.row, "qTotTran5J": 200}))
        self.assertEqual(insights["observation_status"], "AVAILABLE")
        self.assertEqual(insights["relative_volume"], 2)
        self.assertEqual(insights["close_change"], .05)
        self.assertTrue(insights["investigate_activity"])

    def test_missing_history_and_reference_discontinuity_are_explicit(self):
        self.assertEqual(summarize_history([])["observation_status"], "INSUFFICIENT_DATA")
        insights = summarize_history(self.bars({**self.row, "dEven": 20261211}, self.row))
        self.assertEqual(insights["observation_status"], "INSUFFICIENT_DATA")
        self.assertIsNone(insights["close_change"])
        self.assertIsNone(insights["relative_volume"])
