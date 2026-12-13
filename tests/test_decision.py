"""Synthetic examples for rule, ownership, lifecycle, and chronology tests."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import unittest
from uuid import uuid4

from backend.decision import ExecutionEvidence, choose_action, rank_eligible, scan_instrument
from backend.evaluation import PaperOutcome, chronological_report
from backend.paper_accounting import Fill, apply_fill
from backend.signal_lifecycle import check_transition
from backend.strategies import STRATEGIES, assess_strategy, feature_inputs


class DecisionTests(unittest.TestCase):
    def action(self, **overrides):
        inputs = dict(has_data=True, owns_position=False, opportunity=True, entry_confirmed=True,
                      exit_confirmed=True, execution=ExecutionEvidence(True, True, True, True))
        return choose_action(**(inputs | overrides))

    def test_action_and_ownership_gates(self):
        self.assertEqual(self.action(), "BUY")
        self.assertEqual(self.action(owns_position=True), "SELL")
        self.assertEqual(self.action(owns_position=True, exit_confirmed=False), "HOLD")
        self.assertEqual(self.action(owns_position=None), "WAIT")
        self.assertEqual(self.action(execution=ExecutionEvidence()), "WATCH")
        self.assertEqual(self.action(owns_position=True, execution=ExecutionEvidence()), "WAIT")
        self.assertEqual(self.action(has_data=False), "INSUFFICIENT_DATA")
        self.assertEqual(self.action(execution=ExecutionEvidence(restrictions_checked=True, restricted=True)), "AVOID")
        self.assertEqual(self.action(owns_position=True, execution=ExecutionEvidence(restrictions_checked=True, restricted=True)), "WAIT")

    def test_every_strategy_detects_only_in_scope_and_with_required_inputs(self):
        facts = dict(trend=.05, pullback=-.06, momentum=.01, volatility=.03, close=Decimal(12),
                     resistance=Decimal(11), relative_volume=2, nav_premium=-.1,
                     gold_fx_confirmation=True, paper_quantity=10, executable_bid=5, position_stop=6)
        for rule in STRATEGIES:
            with self.subTest(rule=rule.key):
                kind = next(iter(rule.instruments))
                self.assertEqual(assess_strategy(rule, kind, facts)["status"], "DETECTED")
                self.assertEqual(assess_strategy(rule, kind, {})["status"], "INSUFFICIENT_DATA")
                self.assertEqual(assess_strategy(rule, None, facts)["status"], "NOT_APPLICABLE")

    def test_fund_specific_routes_and_no_unvalidated_plan(self):
        now = datetime.now(timezone.utc)
        bars = [{"session_date": f"2026-12-0{day}", "close": str(99 + day), "previous_close_reference": str(98 + day),
                 "volume": 200 if day == 6 else 100, "source_time": None} for day in range(1, 7)]
        finding = scan_instrument("synthetic", {"classification": {"type": "gold_fund"}}, bars, 0, now, now)
        self.assertEqual(finding["status"], "WATCH")
        self.assertIsNone(finding["plan"]["entry_price_zone"])
        rules = {rule["strategy"]: rule["status"] for rule in finding["strategies"]}
        self.assertEqual(rules["gold_fund_valuation"], "INSUFFICIENT_DATA")
        self.assertEqual(rules["breakout_confirmation"], "NOT_APPLICABLE")

    def test_price_window_excludes_current_from_baselines_and_requires_continuity(self):
        bars = [{"session_date": f"2026-11-{day:02}", "close": str(99 + day), "previous_close_reference": str(98 + day),
                 "low": str(98 + day), "high": str(100 + day), "volume": 100, "source_time": None}
                for day in range(1, 22)]
        facts = feature_inputs(bars, 0)
        self.assertEqual(facts["resistance"], Decimal(120))
        self.assertEqual(facts["support"], Decimal(99))
        self.assertGreater(facts["trend"], 0)
        bars[10]["previous_close_reference"] = "1"
        self.assertNotIn("trend", feature_inputs(bars, 0))

    def test_rank_with_complete_eligible_inputs_only(self):
        plan = {"status": "BUY", "validated_net_return": Decimal(".01"), "executable_liquidity": Decimal(100),
                "potential_risk_irr": Decimal(5), "expected_net_reward_irr": Decimal(10)}
        rows = [plan | {"symbol": "b"}, plan | {"symbol": "a", "executable_liquidity": Decimal(150)},
                plan | {"symbol": "c", "status": "WATCH"}, {"symbol": "d", "status": "BUY"}]
        self.assertEqual([row["symbol"] for row in rank_eligible(rows)], ["a", "b"])

    def test_lifecycle_disallows_reopening_terminal_events(self):
        check_transition("CREATED", "WAITING_CONFIRMATION")
        check_transition("WAITING_CONFIRMATION", "ACTIVE")
        check_transition("ACTIVE", "TARGET_REACHED")
        check_transition("ACTIVE", "STOP_REACHED")
        with self.assertRaises(ValueError):
            check_transition("STOP_REACHED", "ACTIVE")

    def test_paper_fill_fees_and_partial_liquidation(self):
        buy = Fill.from_payload(dict(request_id=str(uuid4()), side="BUY", requested_quantity=10, filled_quantity=8,
                                     unit_price_irr="100", fees_irr="8"))
        self.assertEqual(apply_fill(buy, 0, Decimal(0)), (8, Decimal(808), None))
        sell = Fill.from_payload(dict(request_id=str(uuid4()), side="SELL", requested_quantity=4, filled_quantity=4,
                                      unit_price_irr="110", fees_irr="5"))
        self.assertEqual(apply_fill(sell, 8, Decimal(808)), (4, Decimal(404), Decimal(31)))
        with self.assertRaises(ValueError):
            apply_fill(sell, 0, Decimal(0))

    def test_out_of_sample_excludes_backfill_and_boundary_overlap(self):
        base = datetime(2026, 12, 1, tzinfo=timezone.utc)

        def outcome(source, creation, entry, closed, observed):
            return PaperOutcome(*(base + timedelta(days=day) for day in (source, creation, entry, closed, observed)),
                                Decimal(4), Decimal(2), Decimal(100))
        rows = [outcome(0, 0, 1, 2, 2), outcome(3, 3, 4, 5, 5), outcome(4, 4, 5, 6, 6), outcome(6, 5, 6, 7, 7)]
        result = chronological_report(rows, base + timedelta(days=4), base + timedelta(days=8))
        self.assertEqual(result["train"]["closed_exercises"], 1)
        self.assertEqual(result["out_of_sample"]["closed_exercises"], 1)
        self.assertFalse(result["authorizes_actionable_signals"])
