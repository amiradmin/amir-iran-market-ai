"""Django integration tests use synthetic fixtures in a separate test database."""

from datetime import timedelta
from io import StringIO
import json
from uuid import uuid4

from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from backend.instruments import instrument_reference
from backend.models import DailyHistorySnapshot, SignalEvent, SignalOutcome, TradingSignal


class TradingIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
        self.path = "/api/trading/paper-portfolio"
        self.symbol = "خودرو"
        code = instrument_reference()[self.symbol]["ins_code"]
        snapshot = DailyHistorySnapshot.objects.create(
            ins_code=code, retrieved_at=timezone.now() - timedelta(minutes=5),
            source_url="https://example.invalid/synthetic", response_sha256="0" * 64, volume_unit="shares",
            bars=[],
        )
        self.signal = TradingSignal.objects.create(
            snapshot=snapshot, ins_code=code, symbol=self.symbol, strategy="volume_confirmation", version="1.3.0",
            session_date="2026-12-12", action="WATCH", state="WAITING_CONFIRMATION", plan={},
        )
        self.client.get(self.path)

    def post_fill(self, **changes):
        payload = {
            "request_id": str(uuid4()), "symbol": self.symbol, "side": "BUY",
            "requested_quantity": 10, "filled_quantity": 8, "unit_price_irr": "100", "fees_irr": "8",
            "signal_id": self.signal.pk,
        } | changes
        return self.client.post(self.path, json.dumps(payload), content_type="application/json",
                                HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)

    def test_linked_partial_failed_and_closed_outcomes(self):
        request_id = str(uuid4())
        first = self.post_fill(request_id=request_id)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()["execution"], "PARTIAL")
        self.assertEqual(self.post_fill(request_id=request_id).status_code, 200)
        self.assertEqual(self.post_fill(request_id=request_id, fees_irr="9").status_code, 400)
        self.assertEqual(self.post_fill(filled_quantity=0, unit_price_irr=None, fees_irr="0").json()["execution"], "FAILED")
        self.assertEqual(self.client.get(self.path).json()["positions"][0]["quantity"], 8)
        self.assertEqual(self.post_fill(side="SELL", requested_quantity=9, filled_quantity=9).status_code, 400)
        self.assertEqual(self.post_fill(side="SELL", requested_quantity=8, filled_quantity=8,
                                        unit_price_irr="110", fees_irr="5", exit_reason="STOP_REACHED").status_code, 400)
        closed = self.post_fill(side="SELL", requested_quantity=8, filled_quantity=8, unit_price_irr="110", fees_irr="5")
        self.assertEqual(closed.status_code, 201)
        self.assertEqual(self.client.get(self.path).json()["positions"], [])
        outcome = SignalOutcome.objects.get(signal=self.signal)
        self.assertEqual(str(outcome.net_irr), "67.00")
        self.assertEqual(list(SignalEvent.objects.values_list("state", flat=True)), ["ACTIVE", "CLOSED"])
        history = self.client.get("/api/trading/signals").json()
        self.assertEqual(history["signals"][0]["outcome"]["net_irr"], "67.00")
        self.assertEqual(history["paper_summaries"][0]["exercises"], 1)
        through = timezone.now()
        report_stream = StringIO()
        call_command("evaluate_paper_signals", "--strategy", "volume_confirmation", "--rule-version", "1.3.0",
                     "--split", (through - timedelta(days=1)).isoformat(), "--through", through.isoformat(),
                     stdout=report_stream)
        report = json.loads(report_stream.getvalue())
        self.assertEqual(report["out_of_sample"]["closed_exercises"], 1)
        self.assertFalse(report["authorizes_actionable_signals"])

    def test_portfolio_csrf_and_recommendation_abstention(self):
        self.assertEqual(self.client.post(self.path, "{}", content_type="application/json").status_code, 403)
        response = self.client.get("/api/trading/recommendations").json()
        self.assertEqual(response["readiness"], "NOT_READY")
        self.assertEqual(response["ranked_eligible_symbols"], [])
        self.assertTrue(all(row["status"] == "INSUFFICIENT_DATA" for row in response["symbols"]))

    def test_intraday_never_exposes_daily_setups(self):
        response = self.client.get("/api/trading/recommendations?trading_mode=INTRADAY")
        report = response.json()
        self.assertEqual(report["trading_mode"], "INTRADAY")
        self.assertEqual(report["trading_modes"]["INTRADAY"]["data_status"], "INSUFFICIENT_DATA")
        self.assertTrue(all("coverage" not in row and "plan" not in row for row in report["symbols"]))
        self.assertEqual(self.client.get("/api/trading/recommendations?trading_mode=INVALID").status_code, 400)
