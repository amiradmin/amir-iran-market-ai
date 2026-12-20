from collections import Counter
from datetime import timedelta
from types import SimpleNamespace
from django.test import TestCase
from django.utils import timezone
from . import engine, experiment as exp, shadow
from .models import Trial, DirectionShadow


class ExperimentTests(TestCase):
    def test_features(self):
        now = timezone.now()
        rows = {"x":dict(last_price=100)}
        history = [(now-timedelta(minutes=i), {"x":dict(last_price=100+i)}) for i in range(5)]
        self.assertGreater(exp.volatility(history)["x"], 0)
        snap = SimpleNamespace(underlying_observations=dict(rows=rows))
        row = dict(underlying_code="x", bid_size=1, ask_size=2, strike_price=100,
                   bid=4, ask=5, days_remaining_raw=30, option_type="call")
        values = exp.features(row,row,snap,snap)
        self.assertEqual(len(values), exp.EXTRA)
        self.assertEqual(values[-6], 1)
        row["strike_price"] = None
        self.assertEqual(exp.features(row,row,snap,snap)[-6:], [0.]*6)

    def test_gates(self):
        def decision(n=100, estimate=.02, ask=101, votes=5):
            pred = {name:"up" if i<votes else "down" for i,name in enumerate(exp.BASE)}
            e = dict(bid=100, ask=ask, depth=1, learner=dict(estimate=estimate))
            return exp.vote(pred, Counter(n=n), e)["_paper"]["decision"]
        self.assertEqual(decision(), "PAPER")
        for d in [decision(n=99), decision(estimate=0), decision(ask=103), decision(votes=3)]:
            self.assertEqual(d, "WAIT")

    def test_paired_history_and_legacy(self):
        now = timezone.now()
        for i in range(4):
            t = Trial.objects.create(version=engine.VERSION, origin=i+1, horizon=5,
                created=now-timedelta(minutes=10), due=now-timedelta(minutes=5),
                evidence=dict(learner=dict(pool="call-5")), contract=str(i), state="DONE",
                outcome=dict(actual=.02, net=.01, exit_id=10 if i==1 else 8,
                             recorded=now.timestamp()+(1 if i==2 else -200)))
            old = i==3
            pred = dict.fromkeys(exp.BASE,"up")
            if not old:
                pred.update(ensemble="up", _paper=dict(picks=["ensemble"],decision="PAPER"))
            DirectionShadow.objects.create(trial=t, predicted_at=t.created, training_rows=100,
                training_batches=20, predictions=pred, version=shadow.LEGACY if old else shadow.VERSION)
        counts = shadow.score_history(now,10)["call-5"]
        self.assertEqual(counts["n"],1)
        self.assertEqual(counts["lightgbm"],1)
        pools = shadow.report()["pools"]
        self.assertNotIn("ensemble", pools["call-5-v1"]["models"])
        self.assertEqual(pools["call-5"]["models"]["ensemble"]["paper"]["n"],3)

    def test_fixed_notional(self):
        m = exp.metrics([(2,-.25),(1,.5),(2,.125)])
        self.assertEqual(m["curve"],[0,.5,.375])
        self.assertEqual(m["factor"],2.5)
        self.assertEqual(m["drawdown"],.125)
        self.assertEqual(m["expected"],.125)
        self.assertIsNone(exp.metrics([])["win"])

    def test_collector_freezes_extended_features_without_changing_net_model(self):
        from backend.models import OptionsSnapshot
        from unittest.mock import patch
        now = timezone.now().replace(hour=8, minute=0)
        for i in range(6):
            at = now - timedelta(minutes=5-i)
            row = dict(ins_code="100", underlying_code="200", strike_price="100",
                       bid="5", ask="5.05", bid_size=4, ask_size=2, last_price="5",
                       days_remaining_raw=30, option_type="call", volume=10+i, trade_count=i+1,
                       expiry_raw="14051006", expiry_status="REPORTED_UNEXPIRED")
            snap = OptionsSnapshot.objects.create(retrieved_at=at, rows=[row], rejected=0,
                response_sha256=str(i), underlying_observations=dict(retrieved_at_utc=at.isoformat(),
                    rows={"200":{"last_price":95+i}}))
        with patch.object(engine.timezone, "now", return_value=now):
            self.assertEqual(engine.advance(snap)["forecasts"],3)
        e = Trial.objects.first().evidence
        self.assertEqual(len(e["learner"]["x"]),9)
        self.assertEqual(len(exp.vector(e)),9+exp.EXTRA)
        self.assertGreater(e["extra_v2"][5],0)
