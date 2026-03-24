from django.db import models
from django.utils import timezone


class CallType(models.TextChoices):
    VOICE = "VOICE", "Voice"
    SMS = "SMS", "SMS"
    DATA = "DATA", "Data"


class CDRStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSED = "PROCESSED", "Processed"
    FLAGGED = "FLAGGED", "Flagged (fraud suspicion)"
    FAILED = "FAILED", "Failed"
    DLQ = "DLQ", "Dead-letter queue"


class CDR(models.Model):
    call_id = models.CharField(max_length=64, unique=True, db_index=True)
    caller_number = models.CharField(max_length=20, db_index=True)
    callee_number = models.CharField(max_length=20, db_index=True)
    call_type = models.CharField(max_length=10, choices=CallType.choices, default=CallType.VOICE)
    start_time = models.DateTimeField(db_index=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    cost = models.DecimalField(max_digits=10, decimal_places=4, default=0)

    status = models.CharField(max_length=12, choices=CDRStatus.choices, default=CDRStatus.PENDING, db_index=True)
    fraud_score = models.FloatField(null=True, blank=True)
    retry_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True)

    raw_payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_time"]
        indexes = [
            models.Index(fields=["caller_number", "start_time"]),
            models.Index(fields=["status", "created_at"]),
        ]
        verbose_name = "CDR"
        verbose_name_plural = "CDRs"

    def __str__(self):
        return f"{self.call_id} [{self.call_type}] {self.caller_number}→{self.callee_number}"

    @property
    def duration_minutes(self):
        return round(self.duration_seconds / 60, 2)

    def mark_processed(self):
        self.status = CDRStatus.PROCESSED
        self.processed_at = timezone.now()

    def mark_flagged(self, score: float):
        self.fraud_score = score
        self.status = CDRStatus.FLAGGED

    def send_to_dlq(self, reason: str):
        self.status = CDRStatus.DLQ
        self.error_message = reason
