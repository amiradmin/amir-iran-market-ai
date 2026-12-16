from django.test import SimpleTestCase
from backend.options_scanner import discover

class OptionsDiscoveryTests(SimpleTestCase):
    def test_exact_token_and_side(self):
        rows = [
            {"name": "اختیار خرید توان-14050929", "symbol": "نمونه۱", "trade_count": 4},
            {"name": "اختیار فروش توان-14050929", "symbol": "نمونه۲", "trade_count": 2},
            {"name": "اختیار خرید توانا-14050929", "symbol": "نمونه۳"},
            {"name": "صندوق توان", "symbol": "توان"},
        ]
        result = discover(rows, ["توان"], "call")
        self.assertEqual([r["symbol"] for r in result], ["نمونه۱"])
        self.assertEqual(result[0]["decision"], "NOT_READY")
        self.assertEqual(result[0]["identity_status"], "UNVERIFIED")

    def test_empty_selection(self):
        self.assertEqual(discover([{"name":"اختیار خرید توان","symbol":"نمونه"}], []), [])
