import logging

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer

from ..models import Alert, AlertType, AlertSeverity

logger = logging.getLogger(__name__)

FRAUD_SCORE_THRESHOLD = 0.8
COST_THRESHOLD_PER_CALL = 50.0
VOLUME_SPIKE_COUNT = 100


@shared_task(queue="alerts")
def evaluate_thresholds(cdr_id: int) -> dict:
    from apps.cdrs.models import CDR, CDRStatus
    from datetime import timedelta
    from django.utils import timezone

    try:
        cdr = CDR.objects.get(pk=cdr_id)
    except CDR.DoesNotExist:
        return {"status": "cdr_not_found"}

    alerts_fired = []

    if cdr.status == CDRStatus.FLAGGED and cdr.fraud_score >= FRAUD_SCORE_THRESHOLD:
        alert = _create_alert(
            alert_type=AlertType.FRAUD,
            severity=AlertSeverity.CRITICAL,
            caller_number=cdr.caller_number,
            message=f"Fraud detected for {cdr.caller_number} (score={cdr.fraud_score:.2f})",
            metadata={"cdr_id": cdr_id, "fraud_score": cdr.fraud_score},
        )
        alerts_fired.append(alert.pk)

    if float(cdr.cost) >= COST_THRESHOLD_PER_CALL:
        alert = _create_alert(
            alert_type=AlertType.COST_THRESHOLD,
            severity=AlertSeverity.HIGH,
            caller_number=cdr.caller_number,
            message=f"Single call cost €{cdr.cost} exceeds threshold for {cdr.caller_number}",
            metadata={"cdr_id": cdr_id, "cost": str(cdr.cost)},
        )
        alerts_fired.append(alert.pk)

    window_start = cdr.start_time - timedelta(minutes=10)
    count = CDR.objects.filter(
        caller_number=cdr.caller_number,
        start_time__gte=window_start,
        start_time__lte=cdr.start_time,
    ).count()

    if count >= VOLUME_SPIKE_COUNT:
        alert = _create_alert(
            alert_type=AlertType.VOLUME_SPIKE,
            severity=AlertSeverity.HIGH,
            caller_number=cdr.caller_number,
            message=f"Volume spike: {count} calls in 10 min from {cdr.caller_number}",
            metadata={"cdr_id": cdr_id, "call_count": count},
        )
        alerts_fired.append(alert.pk)

    return {"alerts_fired": len(alerts_fired), "alert_ids": alerts_fired}


def _create_alert(alert_type, severity, caller_number, message, metadata) -> Alert:
    alert = Alert.objects.create(
        alert_type=alert_type,
        severity=severity,
        caller_number=caller_number,
        message=message,
        metadata=metadata,
    )
    logger.warning("Alert created: [%s] %s", severity, message)
    _broadcast_alert(alert)
    return alert


def _broadcast_alert(alert: Alert):
    channel_layer = get_channel_layer()
    payload = {
        "type": "alert.message",
        "id": alert.pk,
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "caller_number": alert.caller_number,
        "message": alert.message,
        "metadata": alert.metadata,
        "created_at": alert.created_at.isoformat(),
    }
    try:
        async_to_sync(channel_layer.group_send)("alerts", payload)
    except Exception as exc:
        logger.error("WebSocket broadcast failed: %s", exc)
