from django.conf import settings
from django.db import models


class Notification(models.Model):
    KINDS = [
        ("listing_submitted", "Listing submitted"),
        ("listing_approved", "Listing approved"),
        ("listing_rejected", "Listing rejected"),
        ("listing_suspended", "Listing suspended"),
        ("listing_expiring", "Listing expiring soon"),
        ("listing_expired", "Listing expired"),
        ("new_inquiry", "New inquiry"),
        ("inquiry_reply", "Inquiry reply"),
        ("saved_search_match", "Saved search match"),
        ("saved_ad_update", "Saved advert update"),
        ("new_message", "New message"),
        ("report_update", "Report update"),
        ("security", "Account security"),
        ("general", "General"),
        # Stage 8
        ("welcome", "Welcome"), ("account", "Account"),
        ("payment_confirmed", "Payment confirmed"), ("payment_pending", "Payment being checked"),
        ("payment_failed", "Payment not confirmed"), ("payment_reversed", "Payment reversed"), ("refund", "Refund"),
        ("invoice_issued", "Invoice issued"), ("subscription_activated", "Package active"),
        ("subscription_renewal", "Package renewal due"), ("subscription_expired", "Package expired"),
        ("promotion_activated", "Promotion active"), ("promotion_completed", "Promotion ended"),
        ("moderation", "Moderation notice"),
        ("business", "Business"), ("verification", "Verification"), ("support", "Complaint or support case"),
        ("staff_alert", "Staff alert"), ("marketing", "Offers and news"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30, choices=KINDS, default="general")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=255, blank=True, help_text="Relative app/web path, e.g. /listings/ESK-ABC123")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]

    def __str__(self):
        return f"{self.user} - {self.title}"


class NotificationPreference(models.Model):
    """What a user wants to hear about. Security, moderation and account
    notices are always sent; these switches cover everything else."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preference")
    messages = models.BooleanField(default=True, help_text="New messages and enquiry replies")
    enquiries = models.BooleanField(default=True, help_text="New enquiries on my adverts")
    saved_ads = models.BooleanField(default=True, help_text="Changes to adverts I saved")
    saved_searches = models.BooleanField(default=True, help_text="New adverts matching my saved searches")
    listing_updates = models.BooleanField(default=True, help_text="Approval, expiry and renewal of my adverts")
    email = models.BooleanField(default=True, help_text="Also send by email (when email is set up)")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences of {self.user}"


# notification kind -> preference switch (kinds not listed are always delivered)
KIND_SWITCH = {
    "new_message": "messages", "inquiry_reply": "messages",
    "new_inquiry": "enquiries",
    "saved_ad_update": "saved_ads",
    "saved_search_match": "saved_searches",
    "listing_submitted": "listing_updates", "listing_expiring": "listing_updates", "listing_expired": "listing_updates",
}
