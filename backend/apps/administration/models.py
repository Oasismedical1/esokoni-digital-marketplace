from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models

from apps.core.storage import private_storage

User = settings.AUTH_USER_MODEL


# ---------------- staff and roles ----------------

class AdminRole(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=list, help_text='Permission codes, or ["*"] for everything')
    is_system = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class AdminProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="admin_profile")
    roles = models.ManyToManyField(AdminRole, blank=True, related_name="profiles")
    title = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Admin: {self.user}"


# ---------------- audit ----------------

class AdminActionLog(models.Model):
    """Append-only audit trail: rows cannot be edited or deleted through Django."""
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    actor_email = models.CharField(max_length=254, blank=True)
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=40, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    target_label = models.CharField(max_length=255, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["target_type", "target_id"]), models.Index(fields=["action", "-created_at"])]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionDenied("Audit records cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Audit records cannot be deleted.")


# ---------------- user accounts ----------------

class AccountRestriction(models.Model):
    """A suspension or restriction placed on a user. Accounts are never deleted for this."""
    KINDS = [("suspended", "Suspended (cannot sign in)"), ("restricted", "Restricted (cannot post or message)"),
             ("deactivated", "Deactivated"), ("reverify", "Must re-verify contact details")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="restrictions")
    kind = models.CharField(max_length=12, choices=KINDS)
    reason = models.TextField()
    starts_at = models.DateTimeField(auto_now_add=True)
    ends_at = models.DateTimeField(null=True, blank=True, help_text="Empty = until lifted")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    lift_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-starts_at"]


# ---------------- advert moderation ----------------

class ProhibitedTerm(models.Model):
    """Words or phrases checked automatically when an advert is submitted."""
    ACTIONS = [("block", "Block submission"), ("flag", "Allow but flag for moderator")]
    term = models.CharField(max_length=100, unique=True)
    action = models.CharField(max_length=5, choices=ACTIONS, default="flag")
    reason = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.term


class ListingFlag(models.Model):
    """Automated warning about an advert, for a moderator to look at. Not a verdict."""
    KINDS = [("duplicate_title", "Possible duplicate (same seller, same title)"),
             ("duplicate_photo", "Photo also used in another seller's advert"),
             ("prohibited_term", "Contains a watched word"),
             ("burst", "Many adverts submitted in a short time"),
             ("reported", "Reported by users")]
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="flags")
    kind = models.CharField(max_length=20, choices=KINDS)
    detail = models.CharField(max_length=255, blank=True)
    related_listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ListingAppeal(models.Model):
    STATUSES = [("open", "Open"), ("accepted", "Accepted"), ("declined", "Declined")]
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="appeals")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="listing_appeals")
    decision_appealed = models.CharField(max_length=20, help_text="Listing status when appealed")
    message = models.TextField()
    status = models.CharField(max_length=10, choices=STATUSES, default="open")
    decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    decision_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]


# ---------------- seller verification ----------------

class SellerVerification(models.Model):
    """Identity / trade verification of a PERSON (individual, dealer, agent).
    Businesses are verified on the Business record itself."""
    KINDS = [("individual", "Individual"), ("dealer", "Dealer"), ("agent", "Agent"), ("property_agent", "Property agent")]
    STATUSES = [("not_submitted", "Not submitted"), ("pending", "Pending review"), ("under_review", "Under review"),
                ("needs_documents", "More documents needed"), ("verified", "Verified"), ("rejected", "Rejected"),
                ("expired", "Expired"), ("suspended", "Suspended")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="seller_verifications")
    kind = models.CharField(max_length=15, choices=KINDS, default="individual")
    status = models.CharField(max_length=16, choices=STATUSES, default="not_submitted")
    notes_from_user = models.TextField(blank=True)
    decision_reason = models.TextField(blank=True)
    decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    verified_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "kind"], name="one_verification_per_kind")]


class VerificationDocument(models.Model):
    DOC_TYPES = [("national_id", "National ID"), ("passport", "Passport"), ("driving_permit", "Driving permit"),
                 ("trade_licence", "Trade licence"), ("dealer_certificate", "Dealer certificate"),
                 ("agency_authorisation", "Agency authorisation / mandate"), ("other", "Other")]
    verification = models.ForeignKey(SellerVerification, on_delete=models.CASCADE, related_name="documents")
    doc_type = models.CharField(max_length=25, choices=DOC_TYPES, default="national_id")
    file = models.FileField(upload_to="verification/%Y/%m/", storage=private_storage)
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)


# ---------------- complaints, disputes, support, appeals ----------------

class ComplaintCase(models.Model):
    TYPES = [("complaint", "Complaint"), ("dispute", "Buyer-seller dispute"), ("support", "Support ticket"),
             ("appeal", "Account appeal")]
    CATEGORIES = [("fraud", "Fraud or scam"), ("fake_ad", "Fake advertisement"), ("stolen", "Stolen property"),
                  ("wrong_price", "Incorrect price"), ("misleading_photos", "Misleading photographs"),
                  ("duplicate", "Duplicate advertisement"), ("harassment", "Harassment"),
                  ("suspicious_seller", "Suspicious seller"), ("prohibited", "Prohibited goods"),
                  ("intellectual_property", "Intellectual property"), ("account", "Account or login"),
                  ("payment", "ESOKONI payment / package"), ("other", "Other")]
    PRIORITIES = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]
    STATUSES = [("new", "New"), ("assigned", "Assigned"), ("investigating", "Investigating"),
                ("awaiting_user", "Waiting for the user"), ("escalated", "Escalated"),
                ("resolved", "Resolved"), ("closed", "Closed")]

    number = models.CharField(max_length=30, unique=True)
    case_type = models.CharField(max_length=10, choices=TYPES, default="complaint")
    category = models.CharField(max_length=25, choices=CATEGORIES, default="other")
    priority = models.CharField(max_length=8, choices=PRIORITIES, default="normal")
    status = models.CharField(max_length=14, choices=STATUSES, default="new")
    subject = models.CharField(max_length=200)
    description = models.TextField()
    complainant = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="complaint_cases")
    contact_email = models.EmailField(blank=True, help_text="For people who cannot sign in (e.g. suspended accounts)")
    listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="cases")
    business = models.ForeignKey("businesses.Business", on_delete=models.SET_NULL, null=True, blank=True, related_name="cases")
    against_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases_against")
    report = models.ForeignKey("reports.Report", on_delete=models.SET_NULL, null=True, blank=True, related_name="cases")
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_cases")
    resolution = models.TextField(blank=True, help_text="Shown to the complainant")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "priority"])]

    def __str__(self):
        return f"{self.number}: {self.subject}"


class ComplaintMessage(models.Model):
    case = models.ForeignKey(ComplaintCase, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    from_staff = models.BooleanField(default=False)
    internal = models.BooleanField(default=False, help_text="Internal note: never shown to the user")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class ComplaintEvidence(models.Model):
    case = models.ForeignKey(ComplaintCase, on_delete=models.CASCADE, related_name="evidence")
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    file = models.FileField(upload_to="evidence/%Y/%m/", storage=private_storage)
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)


# ================= Stage 7B =================

class AccountEvent(models.Model):
    """Security-relevant events used by risk checks (sign-ins, contact changes)."""
    KINDS = [("login_ok", "Signed in"), ("login_failed", "Failed sign-in"), ("contact_changed", "Contact details changed"),
             ("password_changed", "Password changed")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name="account_events")
    email_tried = models.CharField(max_length=254, blank=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    detail = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    device = models.CharField(max_length=16, blank=True, help_text="Short fingerprint of the browser/app (Stage 8)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "kind", "-created_at"]), models.Index(fields=["email_tried", "kind"])]


class RiskAlert(models.Model):
    """A warning for staff to review. It is NOT a finding of fraud and never punishes anyone by itself."""
    LEVELS = [("low", "Low - normal"), ("medium", "Medium - monitor"), ("high", "High - investigate")]
    STATUSES = [("open", "Open"), ("reviewing", "Under review"), ("closed_no_action", "Closed - no action"),
                ("closed_action", "Closed - action taken")]
    kind = models.CharField(max_length=40)
    level = models.CharField(max_length=6, choices=LEVELS, default="medium")
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name="risk_alerts")
    listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    business = models.ForeignKey("businesses.Business", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    detail = models.CharField(max_length=255)
    evidence = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="open")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    review_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "level"])]


class RiskAssessment(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="risk_assessment")
    score = models.PositiveIntegerField(default=0)
    level = models.CharField(max_length=6, default="low")
    factors = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class PlatformSetting(models.Model):
    key = models.CharField(max_length=60, unique=True)
    value = models.JSONField(null=True, blank=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.key


class PolicyDocument(models.Model):
    KINDS = [("terms", "Terms and Conditions"), ("privacy", "Privacy Policy"), ("advertiser", "Advertiser Agreement"),
             ("acceptable_use", "Acceptable Use Policy"), ("prohibited_items", "Prohibited Items Policy"),
             ("property_disclaimer", "Property Advertising Disclaimer"), ("refunds", "Subscription and Refund Policy"),
             ("cookies", "Cookie Policy"), ("complaints", "Complaints and Reporting Procedure")]
    kind = models.CharField(max_length=20, choices=KINDS)
    version = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_current = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["kind", "version"], name="unique_policy_version")]


class ConsentRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="consents")
    policy_kind = models.CharField(max_length=20)
    policy_version = models.CharField(max_length=20, blank=True)
    accepted = models.BooleanField(default=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class NotificationTemplate(models.Model):
    """Optional wording override for one kind of notification. Use {title}, {body} for the original text."""
    kind = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=200, default="{title}")
    body = models.TextField(default="{body}")
    is_active = models.BooleanField(default=True)


class DataRequest(models.Model):
    """Privacy requests under Uganda's Data Protection and Privacy Act, 2019."""
    KINDS = [("access", "Access / copy of my data"), ("correction", "Correct my data"),
             ("deletion", "Delete my data"), ("objection", "Object to processing")]
    STATUSES = [("open", "Open"), ("in_progress", "In progress"), ("completed", "Completed"), ("rejected", "Rejected")]
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="data_requests")
    user_email = models.EmailField()
    kind = models.CharField(max_length=12, choices=KINDS)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUSES, default="open")
    response = models.TextField(blank=True)
    handled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    due_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SecurityIncident(models.Model):
    SEVERITIES = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("critical", "Critical")]
    STATUSES = [("open", "Open"), ("contained", "Contained"), ("resolved", "Resolved")]
    title = models.CharField(max_length=200)
    severity = models.CharField(max_length=8, choices=SEVERITIES, default="medium")
    status = models.CharField(max_length=10, choices=STATUSES, default="open")
    description = models.TextField()
    detected_at = models.DateTimeField()
    personal_data_involved = models.BooleanField(default=False)
    affected_users = models.PositiveIntegerField(default=0)
    actions_taken = models.TextField(blank=True)
    regulator_notified_at = models.DateTimeField(null=True, blank=True, help_text="Personal Data Protection Office")
    users_notified_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-detected_at"]
