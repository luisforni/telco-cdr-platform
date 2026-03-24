import logging
from datetime import timedelta

from celery import shared_task
from django.db.models import Sum, Count, Q
from django.utils import timezone

from apps.cdrs.models import CDR, CDRStatus
from apps.reports.models import AggregationReport, ReportPeriod

logger = logging.getLogger(__name__)


@shared_task(queue="aggregations")
def aggregate_stats(period: str = ReportPeriod.HOURLY) -> dict:
    now = timezone.now()

    if period == ReportPeriod.HOURLY:
        period_end = now.replace(minute=0, second=0, microsecond=0)
        period_start = period_end - timedelta(hours=1)
    elif period == ReportPeriod.DAILY:
        period_end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        period_start = period_end - timedelta(days=1)
    else:
        raise ValueError(f"Unsupported period: {period}")

    rows = (
        CDR.objects.filter(start_time__gte=period_start, start_time__lt=period_end)
        .values("caller_number")
        .annotate(
            total_calls=Count("id"),
            total_duration=Sum("duration_seconds"),
            total_cost=Sum("cost"),
            flagged=Count("id", filter=Q(status=CDRStatus.FLAGGED)),
        )
    )

    upserted = 0
    for row in rows:
        AggregationReport.objects.update_or_create(
            caller_number=row["caller_number"],
            period=period,
            period_start=period_start,
            defaults={
                "period_end": period_end,
                "total_calls": row["total_calls"],
                "total_duration_seconds": row["total_duration"] or 0,
                "total_cost": row["total_cost"] or 0,
                "flagged_calls": row["flagged"],
            },
        )
        upserted += 1

    logger.info("aggregate_stats(%s): %d rows upserted for %s–%s", period, upserted, period_start, period_end)
    return {"period": period, "upserted": upserted}
