"""Scanner fixtures are synthetic and never enter the stored market universe."""

from datetime import date, datetime, timezone

from django.test import SimpleTestCase

from backend.market_daily import ENVELOPE, matching_anchors, normalize_daily_market
from backend.market_scanner import research_row, verified_classification


class MarketScannerTests(SimpleTestCase):
    def test_only_ordinary_equity_or_individually_verified_classes_are_eligible(self):
        row = {"ins_code": "55", "flow": 1, "type_code": 300, "instrument_id": "IRO1TEST0001"}
        self.assertEqual(verified_classification(row, {})["type"], "equity")
        self.assertEqual(verified_classification({**row, "flow": 2, "type_code": 303,
                                                  "instrument_id": "IRO3TEST0001"}, {})["type"], "equity")
        self.assertIsNone(verified_classification({**row, "instrument_id": "IRO1TEST0003"}, {}))
        self.assertIsNone(verified_classification({**row, "type_code": 305}, {}))
        self.assertEqual(verified_classification({**row, "type_code": 305},
                         {"55": {"classification": {"type": "gold_fund"}}})["type"], "gold_fund")

    def test_bulk_bar_requires_valid_source_date_and_independent_anchor(self):
        day = date(2026, 12, 12)
        raw = {"insCode": 12345678901234567, "dEven": 0, "qTotTran5J": 50, "zTotTran": 10,
               "priceFirst": 100, "priceMax": 103, "priceMin": 99, "pClosing": 102, "priceYesterday": 95}
        result = normalize_daily_market({ENVELOPE: [raw, {**raw, "insCode": 222, "dEven": 20261211}]},
                                        day, date(2026, 12, 13))
        self.assertEqual(list(result), ["12345678901234567"])
        self.assertEqual(result["12345678901234567"]["source_date_raw"], 0)
        self.assertEqual(matching_anchors(result, {"12345678901234567": {**result["12345678901234567"], "close": "102.0"}}),
                         ["12345678901234567"])
        self.assertEqual(matching_anchors(result, {"12345678901234567": {**result["12345678901234567"], "close": "103"}}), [])

    def test_research_requires_latest_dated_comparison_and_never_promotes_volume_to_buy(self):
        now = datetime.now(timezone.utc)
        kind = {"type": "equity"}
        market = {"ins_code": "55", "symbol": "نماد آزمایشی", "name": ""}
        bars = [{"session_date": f"2026-12-0{index}", "close": str(99 + index),
                 "previous_close_reference": str(98 + index), "volume": 200 if index == 6 else 100,
                 "source_time": None} for index in range(1, 7)]
        lookup = lambda rows, day, status: research_row(market, kind, rows, 0, now, now, day, status)
        self.assertEqual(lookup(bars, "2026-12-06", "OBSERVED")["status"], "WATCH")
        self.assertEqual(lookup(bars, "2026-12-06", "STALE")["status"], "WAIT")
        self.assertEqual(lookup(bars, "2026-12-07", "OBSERVED")["status"], "INSUFFICIENT_DATA")
        short = lookup(bars[-2:], "2026-12-06", "OBSERVED")
        self.assertEqual(short["status"], "INSUFFICIENT_DATA")
        self.assertIn("daily_history", short["missing_confirmations"])
        self.assertIn("strategy_validation", short["missing_confirmations"])

    def test_trend_window_reports_individual_entry_conditions(self):
        now = datetime.now(timezone.utc)
        kind = {"type": "equity"}
        market = {"ins_code": "55", "symbol": "نماد آزمایشی", "name": ""}
        bars = [
            {"session_date": f"2026-11-{index:02}", "close": str(99 + index),
             "previous_close_reference": str(98 + index), "volume": 200 if index == 21 else 100,
             "low": str(97 + index), "high": str(101 + index), "source_time": None}
            for index in range(1, 22)
        ]
        row = research_row(market, kind, bars, 0, now, now, "2026-11-21", "OBSERVED")
        self.assertEqual(row["trend_continuous_sessions"], 21)
        self.assertEqual(len(row["trend_points"]), 21)
        self.assertEqual(row["trend_points"][0], 0)
        self.assertEqual(row["readiness"], "NOT_READY")
        rules = {item["strategy"]: {x["condition"]: x["status"] for x in item["conditions"]}
                 for item in row["entry_diagnostics"]}
        self.assertEqual(rules["trend_pullback"]["pullback_below_average"], "NOT_MET")
        self.assertEqual(rules["trend_pullback"]["positive_close_change"], "MET")
        bars[-2]["previous_close_reference"] = "500"
        incomplete = research_row(market, kind, bars, 0, now, now, "2026-11-21", "OBSERVED")
        self.assertEqual(incomplete["trend_status"], "INSUFFICIENT_DATA")
        self.assertIn("trend_continuity", incomplete["missing_confirmations"])
        self.assertEqual(incomplete["trend_points"], [])
