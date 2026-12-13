"""Synthetic inputs only. These values represent no actual market observations."""

from __future__ import annotations

import unittest

from backend.quantitative import (
    domestic_gold_return_baseline,
    individual_buyer_seller_power,
    last_price_deviation,
    net_individual_money_flow,
    relative_trading_volume,
)


class QuantitativeTests(unittest.TestCase):
    def test_relative_volume(self):
        self.assertEqual(relative_trading_volume(300, 200), 1.5)
        self.assertEqual(relative_trading_volume(0, 200), 0)
        self.assertIsNone(relative_trading_volume(300, 0))

    def test_last_price_deviation(self):
        self.assertAlmostEqual(last_price_deviation(110, 100), 0.1)
        self.assertAlmostEqual(last_price_deviation(90, 100), -0.1)
        self.assertIsNone(last_price_deviation(100, 0))

    def test_individual_power(self):
        self.assertEqual(individual_buyer_seller_power(300, 3, 200, 4), 2)
        self.assertEqual(individual_buyer_seller_power(0, 3, 200, 4), 0)
        for args in [(300, 0, 200, 4), (300, 3, 200, 0), (300, 3, 0, 4)]:
            with self.subTest(args=args):
                self.assertIsNone(individual_buyer_seller_power(*args))
        with self.assertRaises(ValueError):
            individual_buyer_seller_power(300, 1.5, 200, 4)

    def test_money_flow(self):
        self.assertEqual(net_individual_money_flow(200, 500), -300)
        self.assertEqual(net_individual_money_flow(0, 0), 0)
        self.assertEqual(net_individual_money_flow(10**18 + 1, 10**18), 1)

    def test_gold_baseline(self):
        self.assertAlmostEqual(domestic_gold_return_baseline(120, 100), 0.2)
        self.assertAlmostEqual(domestic_gold_return_baseline(80, 100), -0.2)
        self.assertIsNone(domestic_gold_return_baseline(120, 0))

    def test_missing_and_invalid_inputs(self):
        for function, other_args in [
            (relative_trading_volume, (20,)),
            (last_price_deviation, (20,)),
            (individual_buyer_seller_power, (2, 20, 2)),
            (net_individual_money_flow, (20,)),
            (domestic_gold_return_baseline, (20,)),
        ]:
            with self.subTest(function=function.__name__):
                self.assertIsNone(function(None, *other_args))
                for invalid in (-1, float("nan"), float("inf"), True, "20"):
                    with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                        function(invalid, *other_args)

    def test_out_of_range_result(self):
        with self.assertRaises(ValueError):
            relative_trading_volume(1e308, 1e-308)
        with self.assertRaises(ValueError):
            individual_buyer_seller_power(1e308, 1, 1e-308, 1)
