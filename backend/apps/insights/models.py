from django.conf import settings
from django.db import models

METRICS = ["impressions", "views", "contact_reveals", "whatsapp_clicks", "call_clicks", "shares", "saves", "inquiries"]


class ListingDailyStat(models.Model):
    """One row per advert per day. Counters only - no visitor details are stored."""
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="daily_stats")
    day = models.DateField(db_index=True)
    impressions = models.PositiveIntegerField(default=0, help_text="Times the advert card was shown in results or on the homepage")
    views = models.PositiveIntegerField(default=0, help_text="Times the advert page was opened")
    contact_reveals = models.PositiveIntegerField(default=0, help_text="'Show phone' presses")
    whatsapp_clicks = models.PositiveIntegerField(default=0)
    call_clicks = models.PositiveIntegerField(default=0)
    shares = models.PositiveIntegerField(default=0)
    saves = models.PositiveIntegerField(default=0)
    inquiries = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("listing", "day")]
        ordering = ["-day"]

    def __str__(self):
        return f"{self.listing_id} {self.day}"


class BannerDailyStat(models.Model):
    """Impressions and clicks for a banner, for the advertiser's monthly report."""
    banner = models.ForeignKey("content.Banner", on_delete=models.CASCADE, related_name="daily_stats")
    day = models.DateField(db_index=True)
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("banner", "day")]
        ordering = ["-day"]


class AdvertisingEnquiry(models.Model):
    """'Advertise with us' requests from companies wanting banners or packages."""
    STATUSES = [("new", "New"), ("contacted", "Contacted"), ("quoted", "Quoted / invoiced"), ("won", "Won"), ("lost", "Not taken")]
    PLACEMENTS = [("homepage", "Homepage banner"), ("category", "Category banner"), ("package", "Business package"), ("other", "Other / not sure")]
    company = models.CharField(max_length=160)
    contact_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    placement = models.CharField(max_length=12, choices=PLACEMENTS, default="homepage")
    months = models.PositiveIntegerField(default=1)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="new")
    staff_note = models.TextField(blank=True)
    invoice_number = models.CharField(max_length=40, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.company} ({self.get_placement_display()})"
