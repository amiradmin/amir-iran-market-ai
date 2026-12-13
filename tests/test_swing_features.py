"""Synthetic bars exercise price continuity and deterministic feature formulas."""

from datetime import date, timedelta
import unittest

from backend.swing_features import describe_coverage


def synthetic_bars(length: int) -> list[dict]:
    return [
        {
            "session_date": (date(2026, 1, 1) + timedelta(days=index)).isoformat(),
            "close": str(101 + index),
            "previous_close_reference": str(100 + index),
            "high": str(102 + index),
            "low": str(100 + index),
        }
        for index in range(length)
    ]


class SwingFeatureTests(unittest.TestCase):
    def test_constant_slope_and_true_range(self):
        report = describe_coverage(synthetic_bars(40))
        metrics = report["features"]
        self.assertEqual(report["reference_continuous_sessions"], 40)
        self.assertEqual(metrics["rsi14"], 100)
        self.assertEqual(metrics["adx14"], 100)
        self.assertAlmostEqual(metrics["atr14_fraction"], 2 / 140)
        self.assertAlmostEqual(metrics["ema20_distance"], 140 / 130.5 - 1)
        self.assertAlmostEqual(metrics["macd_histogram_fraction"], 0)
        self.assertGreater(metrics["bollinger20_position"], .5)

    def test_discards_prior_values_at_discontinuity(self):
        bars = synthetic_bars(40)
        bars[-14]["previous_close_reference"] = "900"
        report = describe_coverage(bars)
        self.assertEqual(report["accepted_sessions"], 40)
        self.assertEqual(report["reference_continuous_sessions"], 14)
        self.assertTrue(all(value is None for value in report["features"].values()))
        self.assertTrue(all(value == "INSUFFICIENT_DATA" for value in report["feature_status"].values()))

    def test_macd_requires_a_complete_signal_window(self):
        self.assertIsNone(describe_coverage(synthetic_bars(33))["features"]["macd_histogram_fraction"])
        self.assertIsNotNone(describe_coverage(synthetic_bars(34))["features"]["macd_histogram_fraction"])

    def test_flat_price_does_not_invent_ratio(self):
        bars = synthetic_bars(35)
        for row in bars:
            row.update(close="100", previous_close_reference="100", high="100", low="100")
        metrics = describe_coverage(bars)["features"]
        self.assertIsNone(metrics["rsi14"])
        self.assertIsNone(metrics["bollinger20_position"])
        self.assertEqual(metrics["atr14_fraction"], 0)
