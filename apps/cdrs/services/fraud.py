import logging
from datetime import timedelta

from django.utils import timezone

logger = logging.getLogger(__name__)

FRAUD_PREFIXES = {"0900", "0906", "1900", "19"}


class FraudDetectionService:
    FRAUD_SCORE_THRESHOLD = 0.8

    def score(self, cdr) -> float:
        score = 0.0
        score += self._short_high_cost(cdr)
        score += self._excessive_duration(cdr)
        score += self._velocity_check(cdr)
        score += self._fraud_prefix(cdr)
        return min(score, 1.0)

    def _short_high_cost(self, cdr) -> float:
        if cdr.duration_seconds < 3 and float(cdr.cost) > 1.0:
            logger.debug("Rule short_high_cost triggered for CDR %s", cdr.call_id)
            return 0.6
        return 0.0

    def _excessive_duration(self, cdr) -> float:
        if cdr.duration_seconds > 3 * 3600:
            return 0.4
        return 0.0

    def _velocity_check(self, cdr) -> float:
        from apps.cdrs.models import CDR

        window_start = cdr.start_time - timedelta(minutes=10)
        count = (
            CDR.objects.filter(
                caller_number=cdr.caller_number,
                start_time__gte=window_start,
                start_time__lt=cdr.start_time,
            ).count()
        )
        if count > 50:
            return 0.9
        if count > 20:
            return 0.4
        return 0.0

    def _fraud_prefix(self, cdr) -> float:
        for prefix in FRAUD_PREFIXES:
            if cdr.callee_number.startswith(prefix):
                return 0.5
        return 0.0
