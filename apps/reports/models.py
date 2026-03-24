from django.db import models


class ReportPeriod(models.TextChoices):
    HOURLY = "HOURLY", "Hourly"
    DAILY = "DAILY", "Daily"
    MONTHLY = "MONTHLY", "Monthly"


class AggregationReport(models.Model):
    caller_number = models.CharField(max_length=20, db_index=True)
    period = models.CharField(max_length=8, choices=ReportPeriod.choices)
    period_start = models.DateTimeField(db_index=True)
    period_end = models.DateTimeField()

    total_calls = models.PositiveIntegerField(default=0)
    total_duration_seconds = models.PositiveBigIntegerField(default=0)
    total_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    flagged_calls = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("caller_number", "period", "period_start")]
        ordering = ["-period_start"]

    def __str__(self):
        return f"{self.caller_number} {self.period} {self.period_start:%Y-%m-%d %H:%M}"
