from django.db import models


class AlertSeverity(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    CRITICAL = "CRITICAL", "Critical"


class AlertType(models.TextChoices):
    FRAUD = "FRAUD", "Fraud detected"
    COST_THRESHOLD = "COST_THRESHOLD", "Cost threshold exceeded"
    VOLUME_SPIKE = "VOLUME_SPIKE", "Volume spike"


class Alert(models.Model):
    alert_type = models.CharField(max_length=20, choices=AlertType.choices, db_index=True)
    severity = models.CharField(max_length=10, choices=AlertSeverity.choices, default=AlertSeverity.MEDIUM)
    caller_number = models.CharField(max_length=20, blank=True, db_index=True)
    message = models.TextField()
    metadata = models.JSONField(default=dict)
    resolved = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity}] {self.alert_type} — {self.caller_number}"
