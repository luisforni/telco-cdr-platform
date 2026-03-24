import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.cdrs.models import CDR, CallType, CDRStatus
from apps.cdrs.tasks import bulk_ingest_cdrs


NORMAL_PREFIXES = ["611", "612", "666", "699", "34911", "34934"]
FRAUD_PREFIXES = ["0900", "1900", "0906"]


class Command(BaseCommand):
    help = "Seed the database with demo CDR records and trigger processing"

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=200, help="Number of CDRs to generate")
        parser.add_argument("--no-tasks", action="store_true", help="Insert only, skip Celery tasks")

    def handle(self, *args, **options):
        count = options["count"]
        now = timezone.now()
        cdrs = []

        for i in range(count):
            profile = random.choices(["normal", "high_cost", "fraud"], weights=[80, 10, 10])[0]
            caller = f"{random.choice(NORMAL_PREFIXES)}{random.randint(1000000, 9999999)}"

            if profile == "fraud":
                callee = f"{random.choice(FRAUD_PREFIXES)}{random.randint(100000, 999999)}"
                duration = random.randint(1, 2)
                cost = Decimal(str(round(random.uniform(5, 20), 4)))
            elif profile == "high_cost":
                callee = f"{random.choice(NORMAL_PREFIXES)}{random.randint(1000000, 9999999)}"
                duration = random.randint(600, 3600)
                cost = Decimal(str(round(random.uniform(50, 200), 4)))
            else:
                callee = f"{random.choice(NORMAL_PREFIXES)}{random.randint(1000000, 9999999)}"
                duration = random.randint(5, 1800)
                cost = Decimal(str(round(random.uniform(0.01, 5.0), 4)))

            cdrs.append(CDR(
                call_id=f"DEMO-{i:06d}-{random.randint(1000, 9999)}",
                caller_number=caller,
                callee_number=callee,
                call_type=random.choice([CallType.VOICE, CallType.SMS, CallType.DATA]),
                start_time=now - timedelta(seconds=random.randint(0, 86400)),
                duration_seconds=duration,
                cost=cost,
                status=CDRStatus.PENDING,
                raw_payload={"seeded": True, "profile": profile},
            ))

        created = CDR.objects.bulk_create(cdrs, ignore_conflicts=True)
        ids = [c.pk for c in created]
        self.stdout.write(self.style.SUCCESS(f"Created {len(created)} CDRs"))

        if not options["no_tasks"]:
            bulk_ingest_cdrs.apply_async(args=[ids], queue="cdrs")
            self.stdout.write(self.style.SUCCESS("Celery tasks dispatched"))
        else:
            self.stdout.write("Skipped task dispatch (--no-tasks)")
