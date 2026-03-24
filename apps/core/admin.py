from django.contrib import admin
from apps.alerts.models import Alert
from apps.reports.models import AggregationReport


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ["alert_type", "severity", "caller_number", "resolved", "created_at"]
    list_filter = ["resolved", "severity", "alert_type"]
    search_fields = ["caller_number", "message"]
    readonly_fields = ["created_at", "metadata"]


@admin.register(AggregationReport)
class AggregationReportAdmin(admin.ModelAdmin):
    list_display = ["caller_number", "period", "period_start", "total_calls", "total_cost", "flagged_calls"]
    list_filter = ["period"]
    search_fields = ["caller_number"]
    readonly_fields = ["created_at", "updated_at"]
