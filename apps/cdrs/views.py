import csv
import io
import logging

from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser

from .models import CDR, CDRStatus
from .serializers import CDRSerializer, CDRIngestSerializer
from .tasks import process_cdr, bulk_ingest_cdrs

logger = logging.getLogger(__name__)


class CDRViewSet(viewsets.ModelViewSet):
    queryset = CDR.objects.all()
    serializer_class = CDRSerializer
    filterset_fields = ["status", "call_type", "caller_number"]
    search_fields = ["call_id", "caller_number", "callee_number"]
    ordering_fields = ["start_time", "cost", "fraud_score", "created_at"]

    def get_serializer_class(self):
        if self.action == "create":
            return CDRIngestSerializer
        return CDRSerializer

    def perform_create(self, serializer):
        cdr = serializer.save(status=CDRStatus.PENDING)
        process_cdr.apply_async(args=[cdr.pk], queue="cdrs")
        logger.info("CDR %s ingested, task dispatched", cdr.call_id)

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser])
    def bulk(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)

        content = file_obj.read().decode("utf-8")
        reader = csv.DictReader(io.StringIO(content))

        cdrs_to_create = []
        errors = []
        for i, row in enumerate(reader):
            serializer = CDRIngestSerializer(data=row)
            if serializer.is_valid():
                cdrs_to_create.append(CDR(**serializer.validated_data))
            else:
                errors.append({"row": i + 2, "errors": serializer.errors})

        created = CDR.objects.bulk_create(cdrs_to_create, ignore_conflicts=True)
        ids = [cdr.pk for cdr in created]
        bulk_ingest_cdrs.apply_async(args=[ids], queue="cdrs")

        return Response(
            {"created": len(created), "errors": errors},
            status=status.HTTP_202_ACCEPTED,
        )

    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        cdr = self.get_object()
        cdr.status = CDRStatus.PENDING
        cdr.error_message = ""
        cdr.save(update_fields=["status", "error_message"])
        process_cdr.apply_async(args=[cdr.pk], queue="cdrs")
        return Response({"detail": f"CDR {cdr.call_id} re-queued."})

    @action(detail=False, methods=["get"])
    def dlq(self, request):
        qs = CDR.objects.filter(status=CDRStatus.DLQ).order_by("-created_at")
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)
