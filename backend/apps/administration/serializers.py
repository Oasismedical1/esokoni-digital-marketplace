from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (AccountRestriction, AdminActionLog, AdminProfile, AdminRole, ComplaintCase, ComplaintMessage,
                     ListingAppeal, ListingFlag, ProhibitedTerm, SellerVerification)
from .services.accounts import account_status
from .services.complaints import hours_to_resolve

User = get_user_model()


class AdminUserListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone_number", "account_type", "status", "is_staff",
                  "phone_verified", "email_verified", "date_joined", "last_login"]

    def get_status(self, obj):
        return account_status(obj)


class RestrictionSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)

    class Meta:
        model = AccountRestriction
        fields = ["id", "kind", "reason", "starts_at", "ends_at", "created_by_email", "lifted_at", "lift_reason"]


class AuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminActionLog
        fields = ["id", "actor_email", "action", "target_type", "target_id", "target_label", "before", "after",
                  "reason", "ip_address", "created_at"]


class FlagSerializer(serializers.ModelSerializer):
    related = serializers.CharField(source="related_listing.public_reference", read_only=True, default=None)

    class Meta:
        model = ListingFlag
        fields = ["id", "kind", "detail", "related", "is_resolved", "created_at"]


class AppealSerializer(serializers.ModelSerializer):
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True)
    listing_title = serializers.CharField(source="listing.title", read_only=True)
    seller_email = serializers.EmailField(source="seller.email", read_only=True)

    class Meta:
        model = ListingAppeal
        fields = ["id", "listing_reference", "listing_title", "seller_email", "decision_appealed", "message",
                  "status", "decision_note", "created_at", "decided_at"]


class SellerVerificationSerializer(serializers.ModelSerializer):
    documents = serializers.SerializerMethodField()
    user_email = serializers.EmailField(source="user.email", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SellerVerification
        fields = ["id", "user", "user_email", "kind", "status", "status_display", "notes_from_user", "decision_reason",
                  "submitted_at", "decided_at", "verified_until", "documents"]

    def get_documents(self, obj):
        return [{"id": d.id, "doc_type": d.doc_type, "original_name": d.original_name, "size": d.size,
                 "uploaded_at": d.uploaded_at} for d in obj.documents.all()]


class CaseMessageSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = ComplaintMessage
        fields = ["id", "body", "from_staff", "internal", "author_name", "created_at"]

    def get_author_name(self, obj):
        if obj.from_staff:
            return "ESOKONI support"
        return obj.author.first_name if obj.author else "User"


class CaseSerializer(serializers.ModelSerializer):
    """What the complainant sees (no internal notes, no assignee details)."""
    type_display = serializers.CharField(source="get_case_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    messages = serializers.SerializerMethodField()
    evidence_count = serializers.SerializerMethodField()

    class Meta:
        model = ComplaintCase
        fields = ["number", "case_type", "type_display", "category", "status", "status_display", "subject",
                  "description", "resolution", "created_at", "resolved_at", "messages", "evidence_count"]

    def get_messages(self, obj):
        return CaseMessageSerializer(obj.messages.filter(internal=False), many=True).data

    def get_evidence_count(self, obj):
        return obj.evidence.count()


class StaffCaseSerializer(CaseSerializer):
    complainant_email = serializers.SerializerMethodField()
    assigned_to_email = serializers.EmailField(source="assigned_to.email", read_only=True, default=None)
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True, default=None)
    hours_to_resolve = serializers.SerializerMethodField()
    evidence = serializers.SerializerMethodField()

    class Meta(CaseSerializer.Meta):
        fields = CaseSerializer.Meta.fields + ["priority", "complainant_email", "assigned_to_email", "listing_reference",
                                               "business", "against_user", "report", "first_response_at",
                                               "hours_to_resolve", "evidence"]

    def get_messages(self, obj):
        return CaseMessageSerializer(obj.messages.all(), many=True).data

    def get_complainant_email(self, obj):
        return obj.complainant.email if obj.complainant else obj.contact_email

    def get_hours_to_resolve(self, obj):
        return hours_to_resolve(obj)

    def get_evidence(self, obj):
        return [{"id": e.id, "original_name": e.original_name, "size": e.size, "uploaded_at": e.uploaded_at}
                for e in obj.evidence.all()]


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminRole
        fields = ["code", "name", "description", "permissions", "is_system"]


class StaffSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    name = serializers.CharField(source="user.full_name", read_only=True)
    roles = serializers.SlugRelatedField(slug_field="code", many=True, read_only=True)
    user_active = serializers.BooleanField(source="user.is_active", read_only=True)

    class Meta:
        model = AdminProfile
        fields = ["id", "user", "email", "name", "title", "roles", "is_active", "user_active", "created_at"]


class ProhibitedTermSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProhibitedTerm
        fields = ["id", "term", "action", "reason", "is_active"]
