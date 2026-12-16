from datetime import date,timedelta
from django.test import SimpleTestCase
from backend.options_kalman import describe_kalman

class KalmanTests(SimpleTestCase):
    def bars(self,n):
        return [{"session_date":(date(2025,1,1)+timedelta(days=i)).isoformat(),
                 "close":str(100+i),"previous_close_reference":str(99+i) if i else None} for i in range(n)]
    def test_up(self):
        r=describe_kalman(self.bars(80),date(2026,1,1))
        self.assertEqual(r["trend"],"UP")
        self.assertEqual(r["decision"],"NOT_READY")
        self.assertEqual(r["retrospective"]["samples"],59)
    def test_causal(self):
        bars=self.bars(70)
        a=describe_kalman(bars[:50],date(2026,1,1))
        b=describe_kalman(bars,date(2026,1,1))
        self.assertEqual(a["points"][-1],next(p for p in b["points"] if p["session_date"]==a["last_session"]))
    def test_break(self):
        bars=self.bars(70)
        bars[-1]["previous_close_reference"]="1"
        self.assertEqual(describe_kalman(bars,date(2026,1,1))["status"],"INSUFFICIENT_DATA")
