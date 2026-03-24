from rest_framework import serializers
from .models import CDR


class CDRSerializer(serializers.ModelSerializer):
    duration_minutes = serializers.ReadOnlyField()

    class Meta:
        model = CDR
        fields = [
            "id",
            "call_id",
            "caller_number",
            "callee_number",
            "call_type",
            "start_time",
            "duration_seconds",
            "duration_minutes",
            "cost",
            "status",
            "fraud_score",
            "retry_count",
            "created_at",
            "processed_at",
        ]
        read_only_fields = ["status", "fraud_score", "retry_count", "processed_at"]


class CDRIngestSerializer(serializers.ModelSerializer):
    class Meta:
        model = CDR
        fields = [
            "call_id",
            "caller_number",
            "callee_number",
            "call_type",
            "start_time",
            "duration_seconds",
            "cost",
            "raw_payload",
        ]

    def validate_duration_seconds(self, value):
        if value < 0:
            raise serializers.ValidationError("Duration cannot be negative.")
        return value

    def validate_cost(self, value):
        if value < 0:
            raise serializers.ValidationError("Cost cannot be negative.")
        return value
