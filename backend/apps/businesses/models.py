from django.db import models
from django.conf import settings
from django.utils.text import slugify
from django.core.validators import RegexValidator

from apps.core.storage import private_storage

User = settings.AUTH_USER_MODEL

class BusinessType(models.TextChoices):
    COMPANY = 'company', 'Registered Company'
    SOLE = 'sole', 'Sole Proprietorship'
    PARTNERSHIP = 'partnership', 'Partnership'
    RETAIL = 'retail', 'Retail Shop'
    WHOLESALE = 'wholesale', 'Wholesale Business'
    DEALER = 'dealer', 'Motor Vehicle Dealership'
    AGENCY = 'agency', 'Property Agency'
    AGRI = 'agri', 'Agricultural Dealer'
    SERVICE = 'service', 'Service Provider'
    OTHER = 'other', 'Other Business'

class BusinessStatus(models.TextChoices):
    DRAFT = 'draft', 'Draft'
    PENDING = 'pending', 'Pending Verification'
    UNDER_REVIEW = 'under_review', 'Under Review'
    NEEDS_DOCUMENTS = 'needs_documents', 'More Documents Needed'
    VERIFIED = 'verified', 'Verified'
    REJECTED = 'rejected', 'Rejected'
    SUSPENDED = 'suspended', 'Suspended'

class MembershipRole(models.TextChoices):
    OWNER = 'owner', 'Owner'
    ADMIN = 'admin', 'Business Admin'
    MANAGER = 'manager', 'Manager'
    LISTING_MANAGER = 'listing_manager', 'Listing Manager'
    VIEWER = 'viewer', 'Viewer'

class MembershipStatus(models.TextChoices):
    ACTIVE = 'active', 'Active'
    SUSPENDED = 'suspended', 'Suspended'
    REMOVED = 'removed', 'Removed'

class Business(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    business_type = models.CharField(max_length=20, choices=BusinessType.choices, default=BusinessType.OTHER)
    description = models.TextField(blank=True)
    category = models.ForeignKey('categories.Category', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
    registration_number = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    facebook = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    tiktok = models.URLField(blank=True)
    district = models.ForeignKey('locations.District', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
    town = models.ForeignKey('locations.Town', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
    locality = models.ForeignKey('locations.Locality', on_delete=models.SET_NULL, null=True, blank=True, related_name='businesses')
    physical_address = models.CharField(max_length=255, blank=True)
    logo = models.ImageField(upload_to='businesses/logos/', blank=True, null=True)
    banner = models.ImageField(upload_to='businesses/banners/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=BusinessStatus.choices, default=BusinessStatus.DRAFT)
    is_active = models.BooleanField(default=True)
    # Stage 6 - paid promotion flags (kept in step with active promotions by billing)
    is_spotlight = models.BooleanField(default=False)
    is_promoted = models.BooleanField(default=False)
    on_homepage = models.BooleanField(default=False)
    rejection_reason = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_businesses')
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name='owned_businesses')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', '-created_at']), models.Index(fields=['district', 'status'])]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or 'business'
            slug, i = base, 1
            while Business.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                i += 1; slug = f"{base}-{i}"
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self): return self.name

    @property
    def is_verified(self): return self.status == BusinessStatus.VERIFIED

class BusinessMembership(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='business_memberships')
    role = models.CharField(max_length=20, choices=MembershipRole.choices, default=MembershipRole.VIEWER)
    status = models.CharField(max_length=20, choices=MembershipStatus.choices, default=MembershipStatus.ACTIVE)
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='added_memberships')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('business', 'user')]
        ordering = ['-created_at']
        indexes = [models.Index(fields=['business', 'status']), models.Index(fields=['user', 'status'])]

    def __str__(self): return f"{self.user} - {self.business} ({self.role})"

class BusinessDocument(models.Model):
    DOC_TYPES = [('registration', 'Certificate of Registration'), ('licence', 'Trading Licence'), ('tin', 'TIN / Tax Document'), ('id', 'Owner ID'), ('authorisation', 'Agency / Dealership Authorisation'), ('other', 'Other')]
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='documents')
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES, default='other')
    file = models.FileField(upload_to='businesses/docs/%Y/%m/', storage=private_storage)
    original_name = models.CharField(max_length=255, blank=True, default='')
    content_type = models.CharField(max_length=100, blank=True, default='')
    size = models.PositiveIntegerField(default=0)
    notes = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_business_docs')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return f"{self.business} - {self.get_doc_type_display()}"

class BusinessVerificationHistory(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='verification_history')
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    reason = models.TextField(blank=True)
    decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='business_verification_decisions')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    def __str__(self): return f"{self.business} {self.from_status} -> {self.to_status}"


class BusinessActivity(models.Model):
    """Who did what in a business account (staff activity log)."""
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='activity')
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='business_activity')
    action = models.CharField(max_length=60)
    detail = models.CharField(max_length=255, blank=True)
    listing_reference = models.CharField(max_length=24, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['business', '-created_at'])]
        verbose_name_plural = 'business activity'

    def __str__(self):
        return f"{self.business}: {self.action}"


def log_activity(business, actor, action, detail='', listing=None):
    if business is None:
        return None
    return BusinessActivity.objects.create(
        business=business, actor=actor if getattr(actor, 'is_authenticated', False) else None,
        action=action[:60], detail=(detail or '')[:255],
        listing_reference=getattr(listing, 'public_reference', '') or '')
