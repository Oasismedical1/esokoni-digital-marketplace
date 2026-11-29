from django.contrib import admin

from .models import (AccountRestriction, AdminActionLog, AdminProfile, AdminRole, ComplaintCase, ComplaintMessage,
                     ListingAppeal, ListingFlag, ProhibitedTerm, SellerVerification)


@admin.register(AdminRole)
class AdminRoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_system")


@admin.register(AdminProfile)
class AdminProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "is_active")
    filter_horizontal = ("roles",)
    raw_id_fields = ("user", "created_by")


@admin.register(AdminActionLog)
class AdminActionLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_email", "action", "target_type", "target_label", "ip_address")
    list_filter = ("action", "target_type")
    search_fields = ("actor_email", "target_label", "target_id", "reason")
    readonly_fields = [f.name for f in AdminActionLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AccountRestriction)
class AccountRestrictionAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "starts_at", "ends_at", "lifted_at")
    list_filter = ("kind",)
    raw_id_fields = ("user", "created_by", "lifted_by")


@admin.register(ProhibitedTerm)
class ProhibitedTermAdmin(admin.ModelAdmin):
    list_display = ("term", "action", "is_active", "reason")
    list_editable = ("action", "is_active")


@admin.register(ListingFlag)
class ListingFlagAdmin(admin.ModelAdmin):
    list_display = ("listing", "kind", "detail", "is_resolved", "created_at")
    list_filter = ("kind", "is_resolved")
    raw_id_fields = ("listing", "related_listing")


@admin.register(ListingAppeal)
class ListingAppealAdmin(admin.ModelAdmin):
    list_display = ("listing", "seller", "status", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("listing", "seller", "decided_by")


@admin.register(SellerVerification)
class SellerVerificationAdmin(admin.ModelAdmin):
    """Documents are private: open them through the staff API, not here."""
    list_display = ("user", "kind", "status", "submitted_at", "verified_until")
    list_filter = ("kind", "status")
    raw_id_fields = ("user", "decided_by")


class MessageInline(admin.TabularInline):
    model = ComplaintMessage
    extra = 0
    readonly_fields = ("author", "from_staff", "internal", "body", "created_at")


@admin.register(ComplaintCase)
class ComplaintCaseAdmin(admin.ModelAdmin):
    list_display = ("number", "case_type", "category", "priority", "status", "assigned_to", "created_at")
    list_filter = ("case_type", "status", "priority", "category")
    search_fields = ("number", "subject", "complainant__email", "contact_email")
    raw_id_fields = ("complainant", "listing", "business", "against_user", "report", "assigned_to")
    inlines = [MessageInline]


from .models import (AccountEvent, ConsentRecord, DataRequest, NotificationTemplate, PlatformSetting, PolicyDocument,
                     RiskAlert, RiskAssessment, SecurityIncident)


@admin.register(RiskAlert)
class RiskAlertAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "level", "user", "status", "detail")
    list_filter = ("level", "status", "kind")
    raw_id_fields = ("user", "listing", "business", "reviewed_by")


@admin.register(RiskAssessment)
class RiskAssessmentAdmin(admin.ModelAdmin):
    list_display = ("user", "score", "level", "updated_at")
    list_filter = ("level",)
    raw_id_fields = ("user",)


@admin.register(AccountEvent)
class AccountEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "user", "email_tried", "ip_address")
    list_filter = ("kind",)
    search_fields = ("email_tried", "user__email", "ip_address")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PlatformSetting)
class PlatformSettingAdmin(admin.ModelAdmin):
    """Prefer the staff API (/api/v1/admin/settings/), which records every change in the audit trail."""
    list_display = ("key", "value", "updated_by", "updated_at")
    readonly_fields = ("updated_by", "updated_at")


@admin.register(PolicyDocument)
class PolicyDocumentAdmin(admin.ModelAdmin):
    list_display = ("kind", "version", "title", "is_current", "published_at")
    list_filter = ("kind", "is_current")


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "policy_kind", "policy_version", "accepted", "created_at")
    list_filter = ("policy_kind",)
    raw_id_fields = ("user",)

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ("kind", "title", "is_active")


@admin.register(DataRequest)
class DataRequestAdmin(admin.ModelAdmin):
    list_display = ("user_email", "kind", "status", "due_at", "completed_at")
    list_filter = ("kind", "status")
    raw_id_fields = ("user", "handled_by")


@admin.register(SecurityIncident)
class SecurityIncidentAdmin(admin.ModelAdmin):
    list_display = ("title", "severity", "status", "detected_at", "personal_data_involved")
    list_filter = ("severity", "status")
