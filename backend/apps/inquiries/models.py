from django.conf import settings
from django.db import models


class Inquiry(models.Model):
    """A buyer's question about one listing. Signed-in buyers get a message
    thread with the seller; guests leave contact details instead."""
    STATUSES = [("new", "New"), ("read", "Read"), ("replied", "Responded"), ("closed", "Closed"), ("spam", "Spam")]

    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="inquiries")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="inquiries_sent")
    buyer_name = models.CharField(max_length=120, blank=True)
    buyer_phone = models.CharField(max_length=30, blank=True)
    buyer_email = models.EmailField(blank=True)
    subject = models.CharField(max_length=150, blank=True, default="")
    message = models.TextField()
    CONTACT_PREFERENCES = [("in_app", "ESOKONI messages"), ("phone", "Phone call"), ("whatsapp", "WhatsApp")]
    contact_preference = models.CharField(max_length=10, choices=CONTACT_PREFERENCES, default="in_app")
    status = models.CharField(max_length=10, choices=STATUSES, default="new")
    conversation = models.ForeignKey("messaging.Conversation", on_delete=models.SET_NULL, null=True, blank=True, related_name="enquiries")
    responded_at = models.DateTimeField(null=True, blank=True, help_text="First seller response (for response-rate)")
    seller_archived = models.BooleanField(default=False)
    buyer_last_read_at = models.DateTimeField(null=True, blank=True)
    seller_last_read_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_message_at"]
        verbose_name_plural = "inquiries"
        indexes = [models.Index(fields=["listing", "status"]), models.Index(fields=["buyer", "-last_message_at"])]

    def __str__(self):
        return f"Inquiry on {self.listing.public_reference} by {self.buyer or self.buyer_name}"

    @property
    def seller(self):
        return self.listing.seller


class InquiryMessage(models.Model):
    """Legacy (Stage 5 build): replies now live in messaging.Conversation.
    Kept so earlier records are not lost."""
    inquiry = models.ForeignKey(Inquiry, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="inquiry_messages")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"Message on inquiry {self.inquiry_id}"
