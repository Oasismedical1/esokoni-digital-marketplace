import secrets, string
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.categories.models import Category


def _gen_ref():
    alphabet = string.ascii_uppercase + string.digits
    return "ESK-" + "".join(secrets.choice(alphabet) for _ in range(6))


def listing_lifetime_days():
    try:
        from apps.administration.services.platform import listing_days
        return listing_days()
    except Exception:  # settings table not ready (e.g. during migrations)
        return getattr(settings, "ESOKONI_LISTING_DAYS", 30)


class ListingQuerySet(models.QuerySet):
    def live(self):
        """Published and not past its expiry date - what the public may see."""
        now = timezone.now()
        return (self.filter(status="published", seller__is_active=True)
                .filter(models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=now))
                # never show ads of a suspended or deactivated business
                .filter(models.Q(business__isnull=True) |
                        (models.Q(business__is_active=True) & ~models.Q(business__status="suspended"))))


class Listing(models.Model):
    TYPES = [("sale", "For sale"), ("rent", "For rent"), ("lease", "For lease"), ("hire", "For hire"), ("service", "Service offered"), ("opportunity", "Business opportunity")]
    STATUSES = [
        ("draft", "Draft"),
        ("pending", "Pending approval"),
        ("published", "Published"),
        ("rejected", "Rejected"),
        ("expired", "Expired"),
        ("sold", "Sold / unavailable"),
        ("suspended", "Suspended"),
        ("archived", "Archived"),
    ]
    CONDITIONS = [("new", "New"), ("like_new", "Like New"), ("used_good", "Used - Good"), ("used_fair", "Used - Fair"), ("refurbished", "Refurbished"), ("not_applicable", "Not Applicable")]

    public_reference = models.CharField(max_length=24, unique=True, blank=True)
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="marketplace_listings")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="listings")
    listing_type = models.CharField(max_length=20, choices=TYPES)
    title = models.CharField(max_length=180)
    description = models.TextField()
    price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="UGX")
    negotiable = models.BooleanField(default=True)
    PRICE_TYPES = [("fixed", "Fixed price"), ("negotiable", "Negotiable"), ("on_request", "Price on request"),
                   ("free", "Free"), ("contact", "Contact seller")]
    price_type = models.CharField(max_length=12, choices=PRICE_TYPES, default="negotiable")

    # Stage 3 - enhancements
    condition = models.CharField(max_length=20, choices=CONDITIONS, default="not_applicable")

    # Stage 4 completion - who is advertising, and in what capacity
    ADVERTISER_ROLES = [("owner", "Owner"), ("agent", "Agent for the owner"),
                        ("dealer", "Dealer / reseller"), ("business", "Business stock")]
    advertiser_role = models.CharField(max_length=20, choices=ADVERTISER_ROLES, default="owner")
    authorisation_note = models.CharField(max_length=255, blank=True, default="",
                                          help_text="Private: how the agent is authorised (e.g. mandate letter). Never shown publicly.")
    quantity = models.PositiveIntegerField(default=1)
    is_featured = models.BooleanField(default=False)
    # Stage 6 - paid promotion flags (kept in step with active promotions by billing)
    is_boosted = models.BooleanField(default=False)
    is_highlighted = models.BooleanField(default=False)
    is_urgent = models.BooleanField(default=False)
    on_homepage = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)

    # Stage 3 - Uganda location (FK + free text kept for backward compat)
    district = models.ForeignKey("locations.District", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
    town = models.ForeignKey("locations.Town", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
    locality = models.ForeignKey("locations.Locality", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
    location_text = models.CharField(max_length=180, blank=True)

    # Stage 3 - moderation
    status = models.CharField(max_length=20, choices=STATUSES, default="draft")
    review_notes = models.TextField(blank=True, help_text="Why rejected / suspended")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_listings")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Stage 5 - lifecycle dates
    submitted_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    sold_at = models.DateTimeField(null=True, blank=True)
    expiry_reminder_sent_at = models.DateTimeField(null=True, blank=True)

    business = models.ForeignKey('businesses.Business', on_delete=models.SET_NULL, null=True, blank=True, related_name='listings')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_listings')
    last_modified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='modified_listings')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ListingQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def __str__(self):
        return self.title

    @property
    def main_photo(self):
        p = self.photos.filter(is_primary=True).first() or self.photos.first()
        return p.image.url if p and p.image else None

    @property
    def price_label(self):
        if self.price_type == "free":
            return "Free"
        if self.price_type == "on_request":
            return "Price on request"
        if self.price_type == "contact" or self.price is None:
            return "Contact seller"
        amount = f"{self.currency} {self.price:,.0f}"
        return f"{amount} (negotiable)" if self.price_type == "negotiable" else amount

    @property
    def is_live(self):
        return self.status == "published" and (self.expires_at is None or self.expires_at > timezone.now())

    def save(self, *args, **kwargs):
        # keep the old yes/no "negotiable" flag in step with price_type
        if not self.negotiable and self.price_type == "negotiable":
            self.price_type = "fixed"
        self.negotiable = self.price_type == "negotiable"
        if self.price_type in ("on_request", "contact"):
            self.price = None
        elif self.price_type == "free":
            self.price = 0
        if not self.public_reference:
            ref = _gen_ref()
            while Listing.objects.filter(public_reference=ref).exists():
                ref = _gen_ref()
            self.public_reference = ref
        if self.status == "published":
            if not self.published_at:
                self.published_at = timezone.now()
            if not self.expires_at:
                self.expires_at = timezone.now() + timedelta(days=listing_lifetime_days())
        super().save(*args, **kwargs)


class ListingImage(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="listings/%Y/%m/")
    thumbnail = models.ImageField(upload_to="listings/thumbs/%Y/%m/", blank=True, default="")
    caption = models.CharField(max_length=180, blank=True)
    phash = models.CharField(max_length=16, blank=True, default="", db_index=True,
                             help_text="Picture fingerprint used to spot the same photo in other adverts")
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"Photo for {self.listing.title}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_primary:
            ListingImage.objects.filter(listing=self.listing).exclude(pk=self.pk).update(is_primary=False)


class ModerationLog(models.Model):
    """Permanent record of every moderation decision (blueprint Workflow D)."""
    ACTIONS = [
        ("submit", "Submitted"),
        ("approve", "Approved"),
        ("reject", "Rejected"),
        ("suspend", "Suspended"),
        ("reinstate", "Reinstated"),
        ("resubmit_after_edit", "Sent back for review after edit"),
        ("expire", "Expired"),
    ]
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="moderation_logs")
    action = models.CharField(max_length=30, choices=ACTIONS)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20, blank=True)
    reason = models.TextField(blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="listing_moderation_actions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.listing.public_reference}: {self.action}"


class ListingVideo(models.Model):
    """One short video per advert (Stage 8B): an uploaded file or a YouTube/Vimeo link.
    Videos are checked by a moderator; until then only the seller sees them."""
    STATUSES = [("pending", "Waiting for review"), ("approved", "Approved"), ("rejected", "Rejected")]
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="videos")
    file = models.FileField(upload_to="listings/videos/%Y/%m/", blank=True)
    external_url = models.URLField(blank=True, help_text="YouTube or Vimeo link")
    embed_url = models.URLField(blank=True)
    provider = models.CharField(max_length=10, default="upload")  # upload | youtube | vimeo
    content_type = models.CharField(max_length=60, blank=True)
    size_bytes = models.PositiveBigIntegerField(default=0)
    caption = models.CharField(max_length=180, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="pending", db_index=True)
    rejection_reason = models.CharField(max_length=255, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Video for {self.listing_id} ({self.status})"
