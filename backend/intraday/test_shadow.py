"""Synthetic trials only. Exercise native inference and the prospective boundaries."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from . import engine, returns, shadow
from .models import Trial, DirectionShadow


class ShadowTests(TestCase):
    def setUp(self):
        self.now = timezone.now() - timedelta(seconds=1)
        self.history = []
        for i in range(100):
            value = i % 3 - 1
            self.history.append(self.trial(i + 1, value, i // 5 + 110))
        Trial.objects.bulk_create(self.history)
        self.current = self.trial(200, 1)
        self.current.save()

    def trial(self, origin, value, exit_id=None):
        at = self.now - timedelta(minutes=10) if exit_id else self.now
        learner = dict(version=returns.VERSION, pool="call-5", x=[1., value, 0.])
        return Trial(origin=origin, version=engine.VERSION, horizon=5, contract=str(origin),
                     created=at, due=at + timedelta(minutes=5),
                     evidence=dict(learner=learner, change=value * .01),
                     state="DONE" if exit_id else "OPEN",
                     outcome=dict(actual=value * .01, exit_id=exit_id,
                                  recorded=at.timestamp()+300) if exit_id else {})

    def test_native_paired_and_idempotent(self):
        self.assertEqual(shadow.predict(200), 1)
        self.assertEqual(shadow.predict(200), 0)
        item = DirectionShadow.objects.get()
        self.assertEqual(item.training_batches, 20)
        self.assertEqual(item.training_rows, 100)
        self.assertEqual(set(item.predictions), set(shadow.MODELS) | {"_paper"})
        self.assertEqual(item.predictions["xgboost"], "up")
        self.assertEqual(item.predictions["lightgbm"], "up")
        self.assertEqual(shadow.report()["status"], "INSUFFICIENT_DATA")
        self.current.refresh_from_db()
        self.assertEqual(self.current.outcome, {})
        self.current.state = "DONE"
        self.current.outcome = dict(actual=-.02, recorded=self.now.timestamp()+305)
        self.current.save()
        group = shadow.report()["pools"]["call-5"]
        self.assertEqual(group["evaluated"], 1)
        self.assertEqual(group["models"]["xgboost"]["wrong"], 1)
        self.assertEqual(group["models"]["majority"]["accuracy"], 1.)
        self.current.state = "MISSED"
        self.current.save()
        self.assertEqual(shadow.report()["pools"]["call-5"]["missing"], 1)

    def test_no_future_or_same_snapshot_or_other_side(self):
        for i, change in enumerate([{"recorded": self.now.timestamp()}, {"exit_id": 200}]):
            t = self.history[i]
            t.outcome.update(change)
            t.save()
        t = self.history[2]
        t.evidence["learner"]["pool"] = "put-5"
        t.save()
        data, _ = shadow.training_sets(self.now, 200, {"call-5"})
        self.assertEqual(len(data["call-5"]), 97)
        self.assertEqual(shadow.predict(200), 0)

    def test_stale_origin_never_backfilled(self):
        with patch.object(shadow.timezone, "now", return_value=self.now+timedelta(minutes=1)):
            self.assertEqual(shadow.predict(200), 0)
        self.assertFalse(DirectionShadow.objects.exists())

    def test_worker_failure_is_isolated(self):
        from backend.management.commands.collect_options import Command
        command = Command()
        with patch("subprocess.run", side_effect=OSError), patch.object(command.stderr, "write") as log:
            command.start_shadow(200)
            command.shadow_worker.join(2)
            log.assert_called_once()

    def test_collector_launches_only_after_commit(self):
        from types import SimpleNamespace
        from io import StringIO
        from backend.management.commands import collect_options
        command = collect_options.Command(stdout=StringIO())
        snap = SimpleNamespace(pk=200, retrieved_at=self.now, rows=[])
        cycle = dict(reason="FORECAST", forecasts=1, net_estimates=0, active=1, completed=0)
        with patch.object(collect_options, "collect_once", return_value=(snap, True)), \
             patch.object(engine, "advance", return_value=cycle), \
             patch.object(command, "start_shadow") as launch, \
             patch.object(collect_options.time, "sleep", side_effect=StopIteration):
            with self.captureOnCommitCallbacks(execute=True):
                with self.assertRaises(StopIteration):
                    command.handle(loop=True, interval=60)
                launch.assert_not_called()
            launch.assert_called_once_with(200)

    def test_no_fit_with_one_label_or_too_few_batches(self):
        with patch.object(shadow, "fit_predict") as fit:
            for t in self.history:
                t.outcome["actual"] = 0.
            Trial.objects.bulk_update(self.history, ["outcome"])
            self.assertEqual(shadow.predict(200), 0)
            for t in self.history:
                t.outcome.update(actual=t.origin % 2, exit_id=150)
            Trial.objects.bulk_update(self.history, ["outcome"])
            self.assertEqual(shadow.predict(200), 0)
            fit.assert_not_called()
