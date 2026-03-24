from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Alert


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = ["id", "alert_type", "severity", "caller_number", "message", "metadata", "resolved", "created_at"]
        read_only_fields = ["created_at"]


class AlertViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Alert.objects.all()
    serializer_class = AlertSerializer
    filterset_fields = ["resolved", "severity", "alert_type", "caller_number"]
    ordering_fields = ["created_at", "severity"]

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.resolved = True
        alert.save(update_fields=["resolved"])
        return Response({"detail": f"Alert {alert.pk} resolved."})

    @action(detail=False, methods=["get"])
    def active(self, request):
        qs = self.get_queryset().filter(resolved=False)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)
