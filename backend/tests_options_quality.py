from django.test import SimpleTestCase
from backend.options_quality import assess

class QualityTests(SimpleTestCase):
    def test_placeholder(self):
        result = assess({"last_price":"1","trade_count":0,"volume":0,"bid":"10005","ask":None}, "OBSERVED")
        self.assertIsNone(result["last_trade_price"])
        self.assertIsNone(result["spread_fraction"])
        self.assertIn("MISSING_TWO_SIDED_QUOTE", result["flags"])
        self.assertEqual(result["decision"], "NOT_READY")

    def test_spread(self):
        result = assess({"bid":"90","ask":"110","trade_count":1,"volume":2,"last_price":"100"}, "STALE")
        self.assertAlmostEqual(result["spread_fraction"], .2)
        self.assertIn("STALE_SNAPSHOT", result["flags"])
        self.assertEqual(result["last_trade_price"], "100")

    def test_crossed(self):
        self.assertIsNone(assess({"bid":"110","ask":"90"}, "OBSERVED")["spread_fraction"])
