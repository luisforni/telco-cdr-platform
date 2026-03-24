import logging
from celery import shared_task
from celery.utils.log import get_task_logger
from django.utils import timezone

from ..models import CDR, CDRStatus
from ..services.fraud import FraudDetectionService

logger = get_task_logger(__name__)


@shared_task(
    bind=True,
    queue="cdrs",
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
)
def process_cdr(self, cdr_id: int) -> dict:
    try:
        cdr = CDR.objects.get(pk=cdr_id)
    except CDR.DoesNotExist:
        logger.error("CDR %d not found — skipping", cdr_id)
        return {"status": "not_found", "cdr_id": cdr_id}

    if cdr.status != CDRStatus.PENDING:
        logger.info("CDR %d already %s — skipping", cdr_id, cdr.status)
        return {"status": "skipped", "cdr_id": cdr_id}

    try:
        fraud_service = FraudDetectionService()
        score = fraud_service.score(cdr)

        if score >= 0.8:
            cdr.mark_flagged(score)
            logger.warning("CDR %d flagged for fraud (score=%.2f)", cdr_id, score)
        else:
            cdr.mark_processed()

        cdr.save(update_fields=["status", "fraud_score", "processed_at"])

        from apps.alerts.tasks import evaluate_thresholds
        evaluate_thresholds.apply_async(kwargs={"cdr_id": cdr_id}, queue="alerts")

        return {"status": cdr.status, "cdr_id": cdr_id, "fraud_score": score}

    except Exception as exc:
        cdr.retry_count += 1
        cdr.save(update_fields=["retry_count"])

        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            send_to_dlq.apply_async(
                kwargs={"cdr_id": cdr_id, "reason": str(exc)},
                queue="dlq",
            )
            return {"status": "dlq", "cdr_id": cdr_id}


@shared_task(queue="cdrs")
def bulk_ingest_cdrs(cdr_ids: list[int]) -> dict:
    for cdr_id in cdr_ids:
        process_cdr.apply_async(args=[cdr_id], queue="cdrs")

    logger.info("Bulk ingest: dispatched %d CDR tasks", len(cdr_ids))
    return {"dispatched": len(cdr_ids)}


@shared_task(queue="dlq")
def send_to_dlq(cdr_id: int, reason: str) -> dict:
    CDR.objects.filter(pk=cdr_id).update(
        status=CDRStatus.DLQ,
        error_message=reason,
    )
    logger.error("CDR %d moved to DLQ: %s", cdr_id, reason)
    return {"status": "dlq", "cdr_id": cdr_id}
