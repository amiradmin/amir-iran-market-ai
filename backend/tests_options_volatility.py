from datetime import date,timedelta
from math import log,sqrt
from statistics import stdev
from django.test import SimpleTestCase
from backend.options_volatility import describe

class VolatilityTests(SimpleTestCase):
    def bars(self,n):
        start=date(2026,1,1)
        closes=[100+i+(i%2)*2 for i in range(n)]
        return [{"session_date":(start+timedelta(days=i)).isoformat(),"close":str(c),
                 "previous_close_reference":str(closes[i-1]) if i else None} for i,c in enumerate(closes)]
    def test_windows(self):
        bars=self.bars(61)
        r=describe(bars,date(2026,12,16))
        returns=[log(float(b["close"])/float(a["close"])) for a,b in zip(bars,bars[1:])]
        self.assertAlmostEqual(r["hv60"],stdev(returns)*sqrt(252))
        self.assertIsNotNone(r["ewma"])
        self.assertEqual(r["model_input_status"],"NOT_READY")
    def test_break(self):
        bars=self.bars(61)
        bars[-1]["previous_close_reference"]="1"
        r=describe(bars,date(2026,12,16))
        self.assertEqual(r["continuous_sessions"],1)
        self.assertIsNone(r["hv10"])
    def test_short(self):
        self.assertIsNone(describe(self.bars(10),date(2026,12,16))["hv10"])
    def test_future(self):
        self.assertIsNone(describe(self.bars(61),date(2026,1,2))["hv10"])
