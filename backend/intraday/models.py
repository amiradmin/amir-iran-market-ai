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
