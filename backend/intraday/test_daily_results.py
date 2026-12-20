from datetime import datetime, timedelta
from django.test import TestCase

from . import engine, shadow
from .models import Trial, DirectionShadow


class DailyResultsTests(TestCase):
    def test_empty_and_invalid(self):
        self.assertEqual(self.client.get("/api/options/results").json()["dates"], [])
        self.assertEqual(self.client.get("/api/options/results?day=x").status_code, 400)

    def test_tehran_days_and_unsettled(self):
        start = datetime(2026, 12, 20, tzinfo=engine.TEHRAN)
        for i, state in enumerate(["DONE", "DONE", "OPEN", "MISSED", "DONE"]):
            at = start + timedelta(minutes=i-1)
            trial = Trial.objects.create(version=engine.VERSION, origin=i+1, contract=str(i),
                horizon=5, created=at, due=at+timedelta(minutes=5), state=state,
                evidence=dict(change=0, test_entry=True, learner=dict(pool="call-5")),
                outcome=dict(actual=0 if i==1 else -.01, net=None if i==1 else -.02,
                             recorded=at.timestamp()+300) if state=="DONE" else {})
            DirectionShadow.objects.create(version=shadow.VERSION, trial=trial,
                predicted_at=at, training_rows=100, training_batches=20,
                predictions={name:"down" for name in shadow.MODELS})
        data = self.client.get("/api/options/results").json()
        self.assertEqual(data["day"], "2026-12-20")
        self.assertEqual(data["horizons"], [dict(minutes=5, total=4, evaluated=2,
            correct=1, pending=1, missing=1, trades=1, mean_net=-.02)])
        pool = data["pools"]["call-5"]
        self.assertEqual(pool["evaluated"], 2)
        self.assertEqual(pool["models"]["xgboost"]["accuracy"], .5)
        old = self.client.get("/api/options/results?day=2026-12-19").json()
        self.assertEqual(old["horizons"][0]["total"], 1)
