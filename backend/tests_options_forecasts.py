from datetime import date
from decimal import Decimal
from django.test import SimpleTestCase
from backend.options_forecasts import resolve

class ForecastTests(SimpleTestCase):
    def test_future_only(self):
        origin=date(2026,12,15)
        created=date(2026,12,16)
        obs=[(date(2026,12,17),Decimal("101"),Decimal("100")),(date(2026,12,20),Decimal("102"),Decimal("101"))]
        self.assertEqual(resolve(origin,100,2,created,obs)[1],obs[1])
        self.assertEqual(resolve(origin,100,3,created,obs)[0],"PENDING")
    def test_reject_same_day(self):
        d=date(2026,12,16)
        self.assertEqual(resolve(date(2026,12,15),100,1,d,[(d,Decimal("101"),Decimal("100"))])[0],"REJECTED")
    def test_reference_break(self):
        self.assertEqual(resolve(date(2026,12,15),100,1,date(2026,12,16),[(date(2026,12,17),Decimal("101"),Decimal("99"))])[0],"REJECTED")
