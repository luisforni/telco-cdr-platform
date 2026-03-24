from django.contrib import admin
from .models import CDR


@admin.register(CDR)
class CDRAdmin(admin.ModelAdmin):
    list_display = ["call_id", "caller_number", "callee_number", "call_type", "status", "fraud_score", "cost", "start_time"]
    list_filter = ["status", "call_type"]
    search_fields = ["call_id", "caller_number", "callee_number"]
    readonly_fields = ["fraud_score", "retry_count", "processed_at", "created_at", "raw_payload"]
    ordering = ["-start_time"]
    actions = ["reprocess_selected"]

    @admin.action(description="Re-queue selected CDRs for processing")
    def reprocess_selected(self, request, queryset):
        from .tasks import process_cdr
        from .models import CDRStatus
        count = 0
        for cdr in queryset:
            cdr.status = CDRStatus.PENDING
            cdr.error_message = ""
            cdr.save(update_fields=["status", "error_message"])
            process_cdr.apply_async(args=[cdr.pk], queue="cdrs")
            count += 1
        self.message_user(request, f"{count} CDRs re-queued.")
