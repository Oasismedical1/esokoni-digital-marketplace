from django.contrib import admin

from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "target_type", "reason", "status", "outcome", "reporter", "created_at")
    list_filter = ("status", "reason", "target_type", "outcome")
    search_fields = ("details", "listing__public_reference", "reporter__email", "reported_user__email", "business__name")
    raw_id_fields = ("listing", "reported_user", "business", "conversation", "reporter", "handled_by")
    readonly_fields = ("created_at", "updated_at", "resolved_at")
