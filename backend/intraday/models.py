from django.db import models


class Trial(models.Model):
    version = models.CharField(max_length=32)
    contract = models.CharField(max_length=64)
    horizon = models.PositiveSmallIntegerField()
    created = models.DateTimeField()
    due = models.DateTimeField()
    origin = models.BigIntegerField()
    evidence = models.JSONField()
    state = models.CharField(max_length=12, default="OPEN", db_index=True)
    outcome = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["version", "contract", "horizon", "origin"], name="trial_origin"),
            models.UniqueConstraint(fields=["version", "contract", "horizon"], condition=models.Q(state="OPEN"), name="trial_open"),
        ]
        indexes = [models.Index(fields=["contract", "version", "-created"], name="trial_lookup")]


class ReturnLearner(models.Model):
    """Sufficient statistics for one prospective return model."""
    name = models.CharField(max_length=64, primary_key=True)
    stats = models.JSONField(default=dict)
    last_origin = models.BigIntegerField(default=0)


class DirectionShadow(models.Model):
    """Paired, prospective predictions. Settlement belongs to the source trial."""
    trial = models.ForeignKey(Trial, on_delete=models.CASCADE)
    version = models.CharField(max_length=32)
    predicted_at = models.DateTimeField()
    training_rows = models.PositiveIntegerField()
    training_batches = models.PositiveIntegerField()
    predictions = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["version", "trial"], name="unique_direction_shadow")
        ]
