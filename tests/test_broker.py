"""Synthetic data only. No broker requests."""
from datetime import datetime, timedelta, timezone
import json
from unittest import TestCase
from unittest.mock import patch
from backend.intraday.broker import compare, crosscheck


class ComparisonTests(TestCase):
    def setUp(self):
        self.row = dict(symbol="ضكي۱۲", underlying="توان", option_type="call",
                        strike_price="100", contract_size=1000, expiry_raw="20270101",
                        quality={"last_trade_price":"22"})
        self.option = dict(name="ضکی12", underlying="توان", side="اختیار خرید",
                           strike=100, contract_size=1000, expiry="2027-01-01", last=22)
        self.payload = dict(status="OK", received=datetime.now(timezone.utc).isoformat(),
                            matching=1, options=[self.option], sha256="fake")

    def check(self):
        return compare(self.row, self.payload, "2027-01-01")

    def test_exact(self):
        self.assertTrue(self.check()["same_number"])
        self.option["last"] = 20
        self.assertFalse(self.check()["same_number"])
        self.option["last"] = 0
        self.assertIsNone(self.check()["same_number"])

    def test_ambiguous(self):
        self.payload["matching"] = 101
        self.assertEqual(self.check()["status"],"UNVERIFIED_MATCH")
        self.payload["options"] *= 2
        self.payload["matching"] = 2
        self.assertEqual(self.check()["status"],"UNVERIFIED_MATCH")

    def test_wrong_contract(self):
        for k in ("name","underlying","side","expiry","contract_size","strike"):
            with patch.dict(self.option,{k:"different"}):
                self.assertEqual(self.check()["status"],"UNVERIFIED_MATCH")

    def test_expired(self):
        self.payload["received"] = (datetime.now(timezone.utc)-timedelta(seconds=301)).isoformat()
        self.assertEqual(self.check()["status"],"EXPIRED")

    @patch.dict("os.environ", {"BROKER_MCP_ENABLED":"1"})
    @patch("backend.intraday.broker.build_opener")
    def test_bridge(self, opener):
        request = opener.return_value.open
        request.return_value.__enter__.return_value.read.return_value = json.dumps(self.payload).encode()
        self.assertTrue(crosscheck(self.row)["same_number"])
        self.assertIn("expiry=2027-01-01",request.call_args.args[0])
        request.side_effect = TimeoutError()
        self.assertEqual(crosscheck(self.row)["status"],"OFFLINE")
