from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import AggregationReport


class AggregationReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = AggregationReport
        fields = "__all__"


class ReportViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AggregationReport.objects.all()
    serializer_class = AggregationReportSerializer
    filterset_fields = ["caller_number", "period"]
    ordering_fields = ["period_start", "total_cost", "flagged_calls"]

    @action(detail=False, methods=["get"])
    def summary(self, request):
        from django.db.models import Sum, Count
        qs = self.get_queryset()
        data = qs.aggregate(
            total_calls=Sum("total_calls"),
            total_cost=Sum("total_cost"),
            flagged_calls=Sum("flagged_calls"),
            unique_callers=Count("caller_number", distinct=True),
        )
        return Response(data)
