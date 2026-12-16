from django.db import models


class DailyHistorySnapshot(models.Model):
    """An observation of provider history at one retrieval time."""

    ins_code = models.CharField(max_length=32)
    retrieved_at = models.DateTimeField()
    source_url = models.URLField()
    response_sha256 = models.CharField(max_length=64)
    volume_unit = models.CharField(max_length=16)
    bars = models.JSONField()

    class Meta:
        indexes = [models.Index(fields=["ins_code", "-retrieved_at"], name="history_latest_idx")]


class TradingSignal(models.Model):
    """Prospective research record tied to the exact source snapshot."""

    snapshot = models.ForeignKey(DailyHistorySnapshot, on_delete=models.PROTECT)
    ins_code = models.CharField(max_length=32)
    symbol = models.CharField(max_length=32)
    strategy = models.CharField(max_length=40)
    version = models.CharField(max_length=16)
    session_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=20)
    state = models.CharField(max_length=24)
    plan = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ins_code", "strategy", "version", "session_date"],
                                    name="one_signal_per_strategy_session"),
        ]


class SignalEvent(models.Model):
    signal = models.ForeignKey(TradingSignal, on_delete=models.PROTECT, related_name="events")
    state = models.CharField(max_length=24)
    recorded_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=48)


class PaperPortfolio(models.Model):
    """Singleton book for a loopback-only, single-user deployment."""


class PaperFill(models.Model):
    portfolio = models.ForeignKey(PaperPortfolio, on_delete=models.PROTECT)
    signal = models.ForeignKey(TradingSignal, on_delete=models.PROTECT, null=True, related_name="fills")
    request_id = models.UUIDField(unique=True)
    symbol = models.CharField(max_length=32)
    ins_code = models.CharField(max_length=32)
    side = models.CharField(max_length=4)
    exit_reason = models.CharField(max_length=24, default="CLOSED")
    requested_quantity = models.PositiveBigIntegerField()
    filled_quantity = models.PositiveBigIntegerField()
    unit_price_irr = models.DecimalField(max_digits=16, decimal_places=2, null=True)
    fees_irr = models.DecimalField(max_digits=24, decimal_places=2)
    remaining_quantity = models.PositiveBigIntegerField()
    remaining_cost_irr = models.DecimalField(max_digits=28, decimal_places=2)
    realized_net_irr = models.DecimalField(max_digits=28, decimal_places=2, null=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    @property
    def execution(self) -> str:
        if not self.filled_quantity:
            return "FAILED"
        return "FILLED" if self.filled_quantity == self.requested_quantity else "PARTIAL"

    class Meta:
        indexes = [models.Index(fields=["portfolio", "ins_code", "-id"], name="paper_latest_fill_idx")]


class SignalOutcome(models.Model):
    signal = models.OneToOneField(TradingSignal, on_delete=models.PROTECT, related_name="outcome")
    closed_at = models.DateTimeField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    net_irr = models.DecimalField(max_digits=28, decimal_places=2)
    cost_irr = models.DecimalField(max_digits=28, decimal_places=2)
    fees_irr = models.DecimalField(max_digits=28, decimal_places=2)
    execution_assumption = models.CharField(max_length=40)


class MarketDailySnapshot(models.Model):
    """Validated bulk closing records as observed at one retrieval time."""

    session_date = models.DateField()
    retrieved_at = models.DateTimeField()
    source_url = models.URLField()
    response_sha256 = models.CharField(max_length=64)
    anchor_codes = models.JSONField()
    bars = models.JSONField()

    class Meta:
        indexes = [models.Index(fields=["session_date", "-retrieved_at"], name="market_daily_latest_idx")]


class FundNavObservation(models.Model):
    """Provider-reported valuation fields, not verified executable prices."""
    ins_code = models.CharField(max_length=32)
    retrieved_at = models.DateTimeField()
    source_url = models.URLField()
    response_sha256 = models.CharField(max_length=64)
    session_date = models.DateField()
    source_clock = models.CharField(max_length=8)
    redemption = models.CharField(max_length=64)
    subscription = models.CharField(max_length=64)

    class Meta:
        indexes = [models.Index(fields=["ins_code", "-retrieved_at"], name="fund_nav_latest_idx")]


class OptionsSnapshot(models.Model):
    """Append-only source observation; retrieval time is not exchange event time."""
    retrieved_at = models.DateTimeField(unique=True)
    source_url = models.URLField()
    response_sha256 = models.CharField(max_length=64)
    rejected = models.PositiveIntegerField()
    rows = models.JSONField()
    underlying_observations = models.JSONField(default=dict)

    class Meta:
        ordering = ["-retrieved_at"]


class OptionsKalmanForecast(models.Model):
    """Shadow forecast, immutable origin and first eligible observed outcome."""
    ins_code = models.CharField(max_length=32)
    version = models.CharField(max_length=40)
    origin_session = models.DateField()
    horizon = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField()
    origin_snapshot = models.ForeignKey(DailyHistorySnapshot, on_delete=models.PROTECT, related_name="kalman_origins")
    origin_close = models.FloatField()
    predicted_close = models.FloatField()
    outcome_snapshot = models.ForeignKey(DailyHistorySnapshot, on_delete=models.PROTECT, null=True, related_name="kalman_outcomes")
    outcome_session = models.DateField(null=True)
    actual_close = models.FloatField(null=True)
    evaluated_at = models.DateTimeField(null=True)
    state = models.CharField(max_length=24, default="PENDING")
    reason = models.CharField(max_length=64, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["ins_code", "version", "origin_session", "horizon"], name="unique_options_kalman_origin")]
        indexes = [models.Index(fields=["ins_code", "version", "-origin_session"], name="options_kalman_origin_idx")]
