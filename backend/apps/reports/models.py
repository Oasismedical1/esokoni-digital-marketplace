from django.conf import settings
from django.db import models


class Report(models.Model):
    """A user's complaint about an advert, a seller, a business or a conversation.
    Reports never delete anything by themselves: a moderator decides."""
    TARGETS = [("listing", "Advertisement"), ("user", "Seller / user"), ("business", "Business"),
               ("conversation", "Conversation")]
    REASONS = [
        ("fake", "Fake advertisement"), ("scam", "Suspected scam"), ("wrong_description", "Incorrect description"),
        ("wrong_price", "Incorrect price"), ("duplicate", "Duplicate advertisement"),
        ("misleading_photos", "Misleading photographs"), ("harassment", "Harassment or abuse"),
        ("stolen", "Suspected stolen goods"), ("prohibited", "Illegal or prohibited goods"),
        ("spam", "Spam"), ("other", "Other concern"),
    ]
    STATUSES = [("open", "Open"), ("investigating", "Under investigation"), ("resolved", "Resolved")]
    OUTCOMES = [
        ("no_violation", "No violation found"), ("ad_edited", "Advertisement corrected"),
        ("ad_suspended", "Advertisement suspended"), ("ad_removed", "Advertisement removed"),
        ("seller_warned", "Seller warned"), ("seller_suspended", "Seller suspended"),
        ("escalated", "Escalated for further investigation"),
    ]

    target_type = models.CharField(max_length=15, choices=TARGETS)
    listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    reported_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports_against")
    business = models.ForeignKey("businesses.Business", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    conversation = models.ForeignKey("messaging.Conversation", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    reason = models.CharField(max_length=20, choices=REASONS)
    details = models.TextField(blank=True)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="reports_made")
    status = models.CharField(max_length=15, choices=STATUSES, default="open")
    outcome = models.CharField(max_length=20, choices=OUTCOMES, blank=True, default="")
    outcome_note = models.TextField(blank=True, help_text="Shown to the person who reported")
    admin_notes = models.TextField(blank=True, help_text="Private to ESOKONI staff")
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports_handled")
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]

    def __str__(self):
        return f"{self.get_reason_display()} - {self.target_type} ({self.status})"

    @property
    def target_label(self):
        if self.listing_id:
            return f"Advert {self.listing.public_reference}: {self.listing.title}"
        if self.business_id:
            return f"Business {self.business.name}"
        if self.reported_user_id:
            return f"User {self.reported_user.email}"
        if self.conversation_id:
            return f"Conversation {self.conversation_id}"
        return "-"
