from rest_framework import serializers

from .models import Report


class ReportCreateSerializer(serializers.Serializer):
    target_type = serializers.ChoiceField(choices=Report.TARGETS)
    target = serializers.CharField(max_length=100, help_text="Advert reference, user id, business id/slug or conversation id")
    reason = serializers.ChoiceField(choices=Report.REASONS)
    details = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["reason"] == "other" and len((attrs.get("details") or "").strip()) < 10:
            raise serializers.ValidationError({"details": "Please describe the problem."})
        return attrs


class MyReportSerializer(serializers.ModelSerializer):
    reason_display = serializers.CharField(source="get_reason_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    outcome_display = serializers.CharField(source="get_outcome_display", read_only=True)
    target = serializers.CharField(source="target_label", read_only=True)

    class Meta:
        model = Report
        fields = ["id", "target_type", "target", "reason", "reason_display", "details", "status", "status_display",
                  "outcome", "outcome_display", "outcome_note", "created_at", "resolved_at"]


class StaffReportSerializer(MyReportSerializer):
    reporter_email = serializers.EmailField(source="reporter.email", read_only=True, default=None)
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True, default=None)
    reported_user_id = serializers.IntegerField(read_only=True)
    business_id = serializers.IntegerField(read_only=True)
    conversation_id = serializers.IntegerField(read_only=True)
    other_reports_on_target = serializers.SerializerMethodField()

    class Meta(MyReportSerializer.Meta):
        fields = MyReportSerializer.Meta.fields + ["reporter_email", "listing_reference", "reported_user_id",
                                                   "business_id", "conversation_id", "admin_notes",
                                                   "other_reports_on_target"]

    def get_other_reports_on_target(self, obj):
        qs = Report.objects.exclude(pk=obj.pk)
        if obj.listing_id:
            qs = qs.filter(listing_id=obj.listing_id)
        elif obj.business_id:
            qs = qs.filter(business_id=obj.business_id)
        elif obj.reported_user_id:
            qs = qs.filter(reported_user_id=obj.reported_user_id)
        elif obj.conversation_id:
            qs = qs.filter(conversation_id=obj.conversation_id)
        else:
            return 0
        return qs.count()
