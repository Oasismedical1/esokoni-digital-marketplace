"""Stage 8: one communication system for in-app, email, SMS, WhatsApp and push.

The in-app record itself is apps.notifications.Notification (used since Stage 4).
This app adds everything around it: the outbox of events, one delivery record per
channel, provider history, preferences, consent, devices, templates and digests.

Privacy: phone numbers and e-mail addresses are NOT copied into delivery rows; they
are read from the user's account at sending time and only a masked form is kept.
"""
from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL

CHANNELS = [("in_app", "In-app"), ("email", "Email"), ("sms", "SMS"), ("whatsapp", "WhatsApp"), ("push", "Push")]
EXTERNAL_CHANNELS = ["email", "sms", "whatsapp", "push"]


class NotificationEvent(models.Model):
    """Outbox row, written in the same database transaction as the business event.
    `key` stops the same event from being notified twice."""
    key = models.CharField(max_length=190, unique=True, null=True, blank=True)
    event_type = models.CharField(max_length=40, db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notification_events")
    notification = models.ForeignKey("notifications.Notification", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="events")
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event_type} for {self.user_id}"


class NotificationDelivery(models.Model):
    STATUSES = [
        ("pending", "Waiting to send"), ("sending", "Sending"),
        ("sent", "Accepted by provider"),  # NOT the same as delivered
        ("delivered", "Delivered (confirmed by provider)"), ("read", "Read"),
        ("retrying", "Will retry"), ("failed", "Failed"), ("cancelled", "Cancelled"),
    ]
    FINAL = ("sent", "delivered", "read", "failed", "cancelled")
    event = models.ForeignKey(NotificationEvent, on_delete=models.CASCADE, related_name="deliveries")
    notification = models.ForeignKey("notifications.Notification", on_delete=models.CASCADE, null=True, blank=True,
                                     related_name="deliveries")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notification_deliveries")
    channel = models.CharField(max_length=10, choices=CHANNELS)
    provider = models.CharField(max_length=30, blank=True)
    destination = models.CharField(max_length=60, blank=True, help_text="Masked, e.g. +2567******12")
    status = models.CharField(max_length=10, choices=STATUSES, default="pending", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=190, blank=True, db_index=True)
    last_error = models.CharField(max_length=255, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["event", "channel"], name="one_delivery_per_event_channel")]
        indexes = [models.Index(fields=["status", "next_attempt_at"]), models.Index(fields=["channel", "status"])]

    def __str__(self):
        return f"{self.channel} {self.status} ({self.event.event_type})"


class MessageLog(models.Model):
    """History of every call to, and callback from, a provider (no secrets, no full message text)."""
    DIRECTIONS = [("out", "Sent to provider"), ("callback", "Status from provider"), ("in", "Incoming message")]
    delivery = models.ForeignKey(NotificationDelivery, on_delete=models.SET_NULL, null=True, blank=True, related_name="logs")
    channel = models.CharField(max_length=10, choices=CHANNELS)
    provider = models.CharField(max_length=30, blank=True)
    direction = models.CharField(max_length=10, choices=DIRECTIONS, default="out")
    ok = models.BooleanField(default=False)
    status = models.CharField(max_length=40, blank=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=190, blank=True, db_index=True)
    summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CommunicationPreference(models.Model):
    """One switch per (category, channel). Missing rows mean 'use the default'.
    (Called NotificationPreference in the Stage 8 plan; the older per-topic switches in
    apps.notifications still work and are checked first.)"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="communication_preferences")
    category = models.CharField(max_length=30)
    channel = models.CharField(max_length=10, choices=CHANNELS)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "category", "channel"], name="one_pref_per_category_channel")]


class CommunicationConsent(models.Model):
    """Append-only history. The latest row for (user, channel, purpose) is the current answer."""
    PURPOSES = [("service", "Service messages"), ("marketing", "Marketing and offers")]
    SOURCES = [("signup", "Sign-up"), ("settings", "Settings"), ("reply_stop", "Replied STOP"), ("admin", "Staff"),
               ("api", "App")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="communication_consents")
    channel = models.CharField(max_length=10, choices=CHANNELS)
    purpose = models.CharField(max_length=10, choices=PURPOSES)
    granted = models.BooleanField()
    source = models.CharField(max_length=12, choices=SOURCES, default="settings")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "channel", "purpose", "-created_at"])]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Consent history cannot be changed; add a new record instead.")
        super().save(*args, **kwargs)


class DeviceToken(models.Model):
    PLATFORMS = [("android", "Android"), ("ios", "iOS"), ("web", "Web")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="device_tokens")
    token = models.CharField(max_length=512, unique=True)
    platform = models.CharField(max_length=10, choices=PLATFORMS, default="android")
    device_id = models.CharField(max_length=120, blank=True)
    app_version = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    deactivated_reason = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-last_seen_at"]

    def __str__(self):
        return f"{self.platform} device of {self.user_id}"


class ProviderConfiguration(models.Model):
    """Which provider each channel uses and whether it is switched on.
    Passwords and API keys stay in the .env file - never here."""
    channel = models.CharField(max_length=10, choices=CHANNELS, unique=True)
    provider = models.CharField(max_length=30, blank=True, help_text="Empty = the value from .env")
    is_enabled = models.BooleanField(default=True)
    sender_id = models.CharField(max_length=60, blank=True, help_text="SMS sender name, From address, etc.")
    options = models.JSONField(default=dict, blank=True, help_text="Non-secret options, e.g. WhatsApp template names")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    def __str__(self):
        return f"{self.channel}: {self.provider or 'default'}"


class MessageTemplate(models.Model):
    """Wording for one event on one channel (called NotificationTemplate in the Stage 8 plan).
    Placeholders: {title} {body} {link} {url} {first_name} {code} {site} and any event detail."""
    event = models.CharField(max_length=40, help_text="Notification kind (e.g. new_inquiry) or otp / password_reset / "
                                                      "email_verification / welcome")
    channel = models.CharField(max_length=10, choices=CHANNELS)
    language = models.CharField(max_length=8, default="en")
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True, help_text="Plain text (SMS, push, e-mail text part)")
    html = models.TextField(blank=True, help_text="Optional e-mail HTML (wrapped in the ESOKONI layout)")
    whatsapp_template = models.CharField(max_length=100, blank=True, help_text="Approved WhatsApp template name")
    whatsapp_params = models.CharField(max_length=200, blank=True, default="title,body",
                                       help_text="Comma-separated placeholders sent as template parameters, in order")
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["event", "channel"]
        constraints = [models.UniqueConstraint(fields=["event", "channel", "language"], name="one_template_per_event_channel")]

    def __str__(self):
        return f"{self.event} / {self.channel}"


class NotificationDigest(models.Model):
    """Grouped periodic notification, e.g. a daily saved-search summary."""
    FREQUENCIES = [("instant", "As they happen"), ("daily", "Daily"), ("weekly", "Weekly")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notification_digests")
    kind = models.CharField(max_length=40, default="saved_search_match")
    saved_search = models.ForeignKey("favourites.SavedSearch", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="digests")
    frequency = models.CharField(max_length=10, choices=FREQUENCIES, default="instant")
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    items = models.JSONField(default=list, blank=True)
    item_count = models.PositiveIntegerField(default=0)
    notification = models.ForeignKey("notifications.Notification", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class OneTimeCode(models.Model):
    """Codes for phone/e-mail verification and password reset. Only a hash is stored."""
    PURPOSES = [("verify_phone", "Verify phone"), ("verify_email", "Verify e-mail"), ("password_reset", "Password reset"),
                ("staff_2fa", "Staff two-factor sign-in")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="one_time_codes")
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    channel = models.CharField(max_length=10, choices=CHANNELS)
    destination_hash = models.CharField(max_length=64)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "purpose", "-created_at"])]
