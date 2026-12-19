"""Synthetic snapshots only."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase
from backend.models import OptionsSnapshot
from .engine import advance, net, report
from .models import Trial


class TrialTests(TestCase):
    def tick(self, minute, bid, trades, **extra):
        instant = datetime(2026, 1, 3, 7, tzinfo=timezone.utc) + timedelta(minutes=minute)
        row = dict(symbol="fixture", underlying="base", ins_code="2", underlying_code="1", option_type="call",
                   strike_price="90", expiry_raw="fixture", days_remaining_raw=6,
                   expiry_status="REPORTED_UNEXPIRED", bid=str(bid), ask=str(bid+1),
                   bid_size=5, ask_size=5, trade_count=trades, volume=10, last_price=str(bid))
        row.update(extra)
        snap = OptionsSnapshot.objects.create(
            retrieved_at=instant, source_url="https://example.invalid", rejected=0,
            response_sha256=str(minute), rows=[row],
            underlying_observations={"retrieved_at_utc":instant.isoformat(),
                                     "rows":{"1":{"last_price":"100"}}})
        with patch("backend.intraday.engine.timezone.now", return_value=instant):
            advance(snap)
            advance(snap)
        return row

    def setUp(self):
        self.tick(0, 100, 1)
        self.row = self.tick(5, 110, 2)

    def test_prospective(self):
        self.assertEqual(Trial.objects.count(), 3)
        origin = Trial.objects.get(horizon=5)
        self.assertAlmostEqual(origin.evidence["change"], .05)
        self.assertEqual(origin.outcome, {})
        self.tick(6, 112, 3)
        self.tick(10, 114, 4)
        origin.refresh_from_db()
        self.assertEqual(origin.state, "DONE")
        self.assertEqual(origin.outcome["entry"], 113)
        self.assertAlmostEqual(origin.outcome["net"], 114*.999/(113*1.001)-1)
        h = report(self.row)["horizons"][0]
        self.assertEqual(h["paired"], 1)
        self.assertIsNone(h["research"])

    def test_missing_exit(self):
        self.tick(6, 111, 3)
        self.tick(10, 112, 4, bid_size=0)
        h = report(self.row)["horizons"][0]
        self.assertEqual((h["missed"], h["incomplete"], h["mean_net"]), (1, 1, None))

    def test_late_entry(self):
        self.tick(8, 111, 3)
        self.tick(10, 112, 4)
        h = report(self.row)["horizons"][0]
        self.assertEqual((h["n"], h["incomplete"], h["paired"]), (1, 1, 0))

    def test_expired_window(self):
        self.tick(40, 130, 5)
        self.assertEqual(Trial.objects.filter(state="MISSED").count(), 3)
        self.assertLess(net(100, 100), 0)

    def test_flat_trade_counter(self):
        self.tick(10, 111, 2)
        self.assertEqual(Trial.objects.count(), 3)

    def test_scanner_needs_recent_activity_and_valid_prices(self):
        from .scanner import scan_market
        snap = OptionsSnapshot.objects.first()
        prior = OptionsSnapshot.objects.last()
        source = dict(rows=[self.row], retrieved_at_utc=snap.retrieved_at.isoformat(),
                      response_sha256=snap.response_sha256, underlying_observations=snap.underlying_observations)
        def run():
            return scan_market(source, "OBSERVED", snap.retrieved_at, lambda a,b:prior)
        self.assertEqual(run()["liquid"], 0)
        self.row["volume"] += 1
        self.assertEqual(run()["items"][0]["trades"], 1)
        self.assertEqual(run()["decision"], "NOT_READY")
        self.row["ask"] = "0"
        self.assertEqual(run()["items"], [])
        source["response_sha256"] = prior.response_sha256
        self.assertEqual(run()["reason"], "REPEATED")

    def test_ridge_never_learns_from_unrecorded_outcomes(self):
        from types import SimpleNamespace
        from .engine import replay
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        rows = []
        for i in range(22):
            created = start+timedelta(hours=i)
            rows.append(SimpleNamespace(created=created, state="DONE",
                evidence=dict(change=.02, ask=101, bid=100),
                outcome=dict(recorded=created.timestamp()+60, actual=.03, error=.01, baseline=.03, net=.02)))
        self.assertEqual(replay(rows)["n"], 2)
        rows[0].outcome["recorded"] = rows[-1].created.timestamp()+60
        self.assertEqual(replay(rows[::-1])["n"], 1)
        rows[-1].state="MISSED"
        rows[-1].outcome={}
        self.assertEqual(replay(rows)["missing"], 1)

    def test_scenario_withheld_for_missing_outcomes(self):
        from types import SimpleNamespace
        from .engine import scenario
        row = dict(self.row, coverage_issue=None)
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        group = [SimpleNamespace(horizon=15, state="DONE", created=start+timedelta(hours=5*i),
            outcome=dict(actual=.05 if i%2 else -.05)) for i in range(30)]
        self.assertEqual(scenario(row,group)["entry"],111)
        group[0].state="MISSED"
        self.assertIsNone(scenario(row,group))

    def test_timing_endpoint_scans_outside_selected_underlying(self):
        import json
        from django.test import RequestFactory
        from backend.options_views import scan
        self.tick(10, 112, 3, volume=20)
        at = OptionsSnapshot.objects.first().retrieved_at
        with patch("backend.options_history.datetime") as clock, patch("backend.options_views.timezone.now", return_value=at):
            clock.now.return_value = at
            request = RequestFactory().get("/api/options/scan?view=timing&underlying=7")
            payload = json.loads(scan(request).content)
            self.assertEqual(payload["rows"], [])
            self.assertEqual(payload["screen"]["items"][0]["ins_code"], "2")
            request = RequestFactory().get("/api/options/scan?view=timing&underlying=1&contract=2")
            payload = json.loads(scan(request).content)
            self.assertEqual(len(payload["rows"][0]["trial"]["horizons"]), 3)

    def test_scanner_scope_precedes_ranking(self):
        from .scanner import scan_market
        snap, past = OptionsSnapshot.objects.first(), OptionsSnapshot.objects.last()
        for record in [snap, past]:
            template = record.rows[0]
            record.rows = [dict(template, ins_code=str(i+10), underlying_code=str(i),
                                ask=str(int(template["bid"])+i), volume=30 if record == snap else 20)
                           for i in range(1,6)]
            record.underlying_observations["rows"] = {str(i):{"last_price":"100"} for i in range(1,6)}
        source = dict(rows=snap.rows, retrieved_at_utc=snap.retrieved_at.isoformat(),
                      response_sha256=snap.response_sha256, underlying_observations=snap.underlying_observations)
        def run(scope):
            return scan_market(source, "OBSERVED", snap.retrieved_at, lambda a,b:past, scope)
        self.assertEqual(len(run(None)["items"]), 3)
        scoped = run({"4", "5"})
        self.assertEqual(scoped["total"], 2)
        self.assertEqual([i["underlying_code"] for i in scoped["items"]], ["4","5"])
        self.assertEqual(run({"99"})["reason"], "NO_SYMBOLS")

    def test_scan_filter_does_not_change_picker_universe(self):
        import json
        from django.test import RequestFactory
        from backend.options_views import scan
        self.tick(10, 112, 3, volume=20)
        at = OptionsSnapshot.objects.first().retrieved_at
        with patch("backend.options_history.datetime") as clock, patch("backend.options_views.timezone.now", return_value=at):
            clock.now.return_value = at
            def get(value):
                return scan(RequestFactory().get("/api/options/scan", {"view":"timing", "scan_symbols":value}))
            for value in ("", "1,", "bogus", "0"):
                self.assertEqual(get(value).status_code, 400)
            payload = json.loads(get("7,9").content)
            self.assertEqual(payload["screen"]["total"], 0)
            self.assertEqual(len(payload["universe"]), 1)
            self.assertEqual(json.loads(get("1,9").content)["screen"]["liquid"], 1)

    def test_change_needs_new_trade_and_price(self):
        from .observations import annotate
        prior = OptionsSnapshot.objects.last()
        at = prior.retrieved_at + timedelta(minutes=5)
        for override in [{"trade_count":1}, {"last_price":"100"}, {"last_price":None}]:
            self.assertIsNone(annotate([{**self.row, **override}], at, prior)[0]["price_change_seen"])
        changed = annotate([self.row], at, prior)
        self.assertEqual(changed[0]["price_change_seen"], at.isoformat())
        prior.rows = changed
        prior.retrieved_at = at
        self.assertEqual(annotate([self.row], at+timedelta(minutes=1), prior)[0]["price_change_seen"], at.isoformat())
        self.assertNotIn("price_change_seen", annotate([self.row], at+timedelta(days=1), prior)[0])

    def test_general_market_status_is_optional(self):
        from .observations import venue
        with patch("backend.intraday.observations.urlopen") as fetch:
            body = fetch.return_value.__enter__.return_value
            body.read.return_value = b'{"marketOverview":{"marketStateTitle":"open","lastDataDEven":20260103}}'
            self.assertEqual(venue("1")["title"], "open")
            body.read.return_value = b'{}'
            self.assertIsNone(venue("2"))
            fetch.side_effect = TimeoutError()
            self.assertIsNone(venue("1"))

    def test_repeated_payload_preserves_symbol_counts(self):
        from .scanner import scan_market
        snap, past = OptionsSnapshot.objects.first(), OptionsSnapshot.objects.last()
        source = dict(rows=snap.rows, retrieved_at_utc=snap.retrieved_at.isoformat(),
                      response_sha256=past.response_sha256)
        report = scan_market(source, "OBSERVED", snap.retrieved_at, lambda a,b:past, {"1","7"})
        self.assertEqual(report["reason"], "REPEATED")
        self.assertEqual({i["code"]:i["total"] for i in report["symbols"]},{"1":1,"7":0})

    def test_return_training_is_once_and_after_forecast(self):
        from .models import ReturnLearner
        from .returns import VERSION
        self.tick(6,112,3)
        self.tick(10,114,4)
        stats = ReturnLearner.objects.get(name=VERSION).stats
        self.assertEqual(stats["call-5"]["rows"], 1)
        self.assertNotIn("call-15",stats)
        self.assertNotIn("put-5",stats)
        fresh = Trial.objects.get(horizon=5,state="OPEN")
        self.assertEqual(fresh.evidence["learner"]["rows"],0)
        self.assertIsNone(fresh.evidence["learner"]["estimate"])
        self.tick(11,115,5)
        self.tick(15,117,6)
        self.assertEqual(Trial.objects.get(horizon=5,state="OPEN").evidence["learner"]["rows"],1)

    def test_missing_fill_never_teaches_zero_return(self):
        from .models import ReturnLearner
        self.tick(10,110,3)
        self.assertNotIn("call-5",ReturnLearner.objects.get().stats)

    def test_ridge_needs_distinct_batches(self):
        from .returns import train, weights
        stats = {}
        for i in range(100):
            train(stats,[1.,(-1.)**i],.02*(-1.)**i,1)
        self.assertIsNone(weights(stats))
        for i in range(20):
            train(stats,[1.,(-1.)**i],.02*(-1.)**i,i+2)
        intercept,slope = weights(stats)
        self.assertAlmostEqual(intercept,0)
        self.assertAlmostEqual(slope,120*.02/125)

    def test_net_model_reports_costs_and_missing_opportunities(self):
        from types import SimpleNamespace
        from .returns import performance, VERSION
        def trial(y, p, status="DONE"):
            return SimpleNamespace(evidence={"learner":dict(version=VERSION,estimate=p,baseline=-.01)},
                                   outcome={"net":y},state=status)
        result = performance([trial(.02,.01),trial(-.04,.01),trial(-.02,-.01),
                              trial(None,.01,"MISSED"),trial(None,.01,"OPEN")])
        self.assertEqual((result["n"],result["wins"],result["selected"],result["unpriced"]),(3,1,2,1))
        self.assertAlmostEqual(result["mean_net"],-.01)
        self.assertAlmostEqual(result["mae"],.07/3)
        self.assertAlmostEqual(result["baseline"],.07/3)

    def test_persisted_forecast_is_scored_only_after_exit(self):
        from .models import ReturnLearner
        from .returns import train, VERSION
        self.tick(6,111,3)
        state = ReturnLearner.objects.get(name=VERSION)
        pool = state.stats.setdefault("call-5",{})
        for i in range(100):
            train(pool,[1.]+[0.]*8,.02,i+100)
        state.save()
        self.tick(10,114,4)
        prediction = Trial.objects.get(horizon=5,state="OPEN").evidence["learner"]
        self.assertAlmostEqual(prediction["estimate"],.02*100/105)
        self.assertEqual(report(self.row)["horizons"][0]["net_model"]["n"],0)
        self.tick(11,115,5)
        self.tick(15,120,6)
        result = report(self.row)["horizons"][0]["net_model"]
        self.assertEqual((result["n"],result["wins"]),(1,1))
        self.assertAlmostEqual(result["mean_net"],net(116,120))
        self.assertAlmostEqual(result["mae"],abs(net(116,120)-prediction["estimate"]))


class CollectorOpeningTests(TestCase):
    def test_opening_loop_without_browser(self):
        from io import StringIO
        from types import SimpleNamespace
        from django.core.management import call_command
        from backend.options_history import processing
        from backend.options_coverage import TEHRAN

        # Synthetic opening with no executable quotes before 09:00.
        open_at = datetime(2026, 12, 19, 9, tzinfo=TEHRAN)
        minute = -1
        cycles = {}

        def feed(*, fresh):
            self.assertTrue(fresh)
            at = open_at + timedelta(minutes=minute)
            bid = 100+minute if minute >= 0 else 0
            row = dict(symbol="fixture", underlying="base", ins_code="2", underlying_code="1",
                       option_type="call", strike_price="90", expiry_raw="20270101",
                       expiry_status="REPORTED_UNEXPIRED", days_remaining_raw=13,
                       bid=str(bid), ask=str(bid+1), last_price=str(bid), bid_size=5,
                       ask_size=5, trade_count=minute+1, volume=10*(minute+1))
            return dict(retrieved_at_utc=at.isoformat(), rows=[row], rejected=0,
                        source_url="https://example.invalid", response_sha256=str(minute)), "OBSERVED"

        def market(*, bypass_cache):
            self.assertTrue(bypass_cache)
            return SimpleNamespace(retrieved_at=open_at+timedelta(minutes=minute),
                                   response_sha256="fixture",rows=[{"ins_code":"1","last_price":"100"}]), "OBSERVED"

        class EndLoop(Exception):
            pass

        def step(seconds):
            nonlocal minute
            cycles[minute] = processing()
            if minute == 35:
                raise EndLoop()
            minute += 1

        with patch("backend.options_history.snapshot", side_effect=feed), \
             patch("backend.options_history.market_snapshot", side_effect=market), \
             patch("backend.intraday.observations.venue", return_value=None), \
             patch("backend.intraday.engine.timezone.now", side_effect=lambda:open_at+timedelta(minutes=minute)), \
             patch("backend.management.commands.collect_options.time.sleep", side_effect=step), \
             self.assertRaises(EndLoop):
            call_command("collect_options", loop=True, interval=60, stdout=StringIO())
        self.assertEqual(OptionsSnapshot.objects.count(),37)
        self.assertTrue(all(cycles[i]["forecasts"]==0 for i in range(-1,5)))
        self.assertEqual(cycles[5]["forecasts"],3)
        self.assertEqual(cycles[5]["net_estimates"],0)
        self.assertEqual(cycles[10]["completed"],1)
        self.assertEqual(set(Trial.objects.filter(state="DONE").values_list("horizon",flat=True)),{5,15,30})

    def test_missing_source_and_transient_database_error(self):
        from io import StringIO
        from django.db import DatabaseError
        from django.core.management import call_command
        class EndLoop(Exception):
            pass
        with patch("backend.management.commands.collect_options.collect_once",
                   side_effect=[None, (OptionsSnapshot(pk=1,rows=[],retrieved_at=datetime.now(timezone.utc)),False)]) as collect, \
             patch("backend.intraday.engine.advance",side_effect=[DatabaseError(),None]) as run, \
             patch("backend.management.commands.collect_options.time.sleep",side_effect=[None,None,EndLoop()]), \
             self.assertRaises(EndLoop):
            call_command("collect_options", loop=True, stdout=StringIO(),stderr=StringIO())
        self.assertEqual(collect.call_count,2)
        self.assertEqual(run.call_count,2)

    def test_collector_bypasses_cache_but_never_promotes_stale_data(self):
        from django.core.cache import cache
        from backend import options_feed, market_watch
        now = datetime.now(timezone.utc)
        option_key = "options:bulk:v2"
        base_key = "tsetmc:market-watch:snapshot"
        cache.set(option_key, {"retrieved_at_utc":now.isoformat()}, 60)
        cache.set(base_key, market_watch.Snapshot([],now,"fixture",0),60)
        self.addCleanup(cache.delete_many,[option_key,base_key,base_key+":backoff"])
        with patch.object(options_feed,"urlopen",side_effect=TimeoutError()) as options, \
             patch.object(market_watch,"_download",return_value=None) as base:
            self.assertEqual(options_feed.snapshot()[1],"OBSERVED")
            self.assertEqual(market_watch.market_snapshot()[1],"OBSERVED")
            self.assertEqual(options_feed.snapshot(fresh=True)[1],"STALE")
            self.assertEqual(market_watch.market_snapshot(bypass_cache=True)[1],"STALE")
            options.assert_called_once()
            base.assert_called_once()
