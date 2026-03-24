import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from django.utils import timezone

from apps.cdrs.models import CDR, CDRStatus, CallType
from apps.cdrs.services.fraud import FraudDetectionService
from apps.cdrs.tasks import process_cdr, send_to_dlq


@pytest.fixture
def pending_cdr(db):
    return CDR.objects.create(
        call_id="TEST-001",
        caller_number="666123456",
        callee_number="612987654",
        call_type=CallType.VOICE,
        start_time=timezone.now(),
        duration_seconds=120,
        cost=Decimal("1.50"),
        status=CDRStatus.PENDING,
    )


@pytest.fixture
def fraud_cdr(db):
    return CDR.objects.create(
        call_id="TEST-FRAUD-001",
        caller_number="666999000",
        callee_number="0900123456",
        call_type=CallType.VOICE,
        start_time=timezone.now(),
        duration_seconds=1,
        cost=Decimal("15.00"),
        status=CDRStatus.PENDING,
    )


class TestFraudDetectionService:
    def test_normal_call_scores_zero(self, pending_cdr):
        service = FraudDetectionService()
        score = service.score(pending_cdr)
        assert score == 0.0

    def test_fraud_prefix_adds_score(self, fraud_cdr):
        service = FraudDetectionService()
        score = service.score(fraud_cdr)
        assert score >= 0.5

    def test_short_high_cost_triggers(self, db):
        cdr = CDR(
            call_id="X",
            caller_number="611000000",
            callee_number="611000001",
            start_time=timezone.now(),
            duration_seconds=1,
            cost=Decimal("5.00"),
        )
        service = FraudDetectionService()
        assert service._short_high_cost(cdr) == 0.6

    def test_score_capped_at_one(self, fraud_cdr):
        service = FraudDetectionService()
        score = service.score(fraud_cdr)
        assert score <= 1.0


class TestProcessCdrTask:
    @patch("apps.alerts.tasks.evaluate_thresholds.apply_async")
    def test_clean_cdr_becomes_processed(self, mock_alert, pending_cdr):
        with patch.object(FraudDetectionService, "score", return_value=0.1):
            result = process_cdr(pending_cdr.pk)

        pending_cdr.refresh_from_db()
        assert pending_cdr.status == CDRStatus.PROCESSED
        assert result["status"] == CDRStatus.PROCESSED

    @patch("apps.alerts.tasks.evaluate_thresholds.apply_async")
    def test_high_score_cdr_becomes_flagged(self, mock_alert, pending_cdr):
        with patch.object(FraudDetectionService, "score", return_value=0.95):
            result = process_cdr(pending_cdr.pk)

        pending_cdr.refresh_from_db()
        assert pending_cdr.status == CDRStatus.FLAGGED
        assert pending_cdr.fraud_score == 0.95

    def test_nonexistent_cdr_returns_not_found(self, db):
        result = process_cdr(99999)
        assert result["status"] == "not_found"

    def test_already_processed_cdr_is_skipped(self, db, pending_cdr):
        pending_cdr.status = CDRStatus.PROCESSED
        pending_cdr.save()
        result = process_cdr(pending_cdr.pk)
        assert result["status"] == "skipped"


class TestDLQTask:
    def test_send_to_dlq_marks_record(self, db, pending_cdr):
        send_to_dlq(pending_cdr.pk, reason="Simulated failure")
        pending_cdr.refresh_from_db()
        assert pending_cdr.status == CDRStatus.DLQ
        assert "Simulated failure" in pending_cdr.error_message
