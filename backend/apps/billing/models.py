"""ESOKONI billing: plans, subscriptions, promotions, invoices, Pesapal payments,
receipts, refunds and the financial audit trail. All amounts are UGX."""
from django.conf import settings
from django.db import models
from django.db.models import Q

User = settings.AUTH_USER_MODEL
MONEY = dict(max_digits=14, decimal_places=2)


class Plan(models.Model):
    """A subscription package. Prices and limits are set in admin, never in code.
    Blank limits mean 'no limit'."""
    AUDIENCES = [("free", "Free"), ("individual", "Individual"), ("business", "Business"),
                 ("dealer", "Dealer"), ("agent", "Agent"), ("enterprise", "Enterprise")]
    SUBJECTS = [("personal", "Personal account only"), ("business", "Business only"), ("any", "Personal or business")]

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    audience = models.CharField(max_length=15, choices=AUDIENCES)
    subject = models.CharField(max_length=10, choices=SUBJECTS, default="any")
    description = models.TextField(blank=True)
    features = models.JSONField(default=list, blank=True, help_text='Bullet points shown to sellers, e.g. ["Business profile", "3 featured credits"]')
    price = models.DecimalField(default=0, **MONEY)
    currency = models.CharField(max_length=3, default="UGX")
    period_days = models.PositiveIntegerField(default=30)
    is_free = models.BooleanField(default=False, help_text="The permanent free package (exactly one should be ticked)")
    is_active = models.BooleanField(default=True, help_text="Available to choose")
    is_public = models.BooleanField(default=True, help_text="Untick for custom/enterprise plans set up by staff")
    max_active_listings = models.PositiveIntegerField(null=True, blank=True)
    max_photos_per_listing = models.PositiveIntegerField(null=True, blank=True)
    max_staff = models.PositiveIntegerField(null=True, blank=True, help_text="Business staff besides the owner")
    featured_credits = models.PositiveIntegerField(default=0, help_text="Free featured-advert credits each period")
    promotion_discount_percent = models.PositiveIntegerField(default=0)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "price"]

    def __str__(self):
        return self.name

    def allowed_for(self, business):
        if self.subject == "personal":
            return business is None
        if self.subject == "business":
            return business is not None
        return True


class Subscription(models.Model):
    """Paid package for EITHER a personal account (business empty) OR one business.
    A business never shares its entitlements with another business or a person."""
    STATUSES = [("pending", "Awaiting payment"), ("active", "Active"), ("expired", "Expired"),
                ("ended", "Ended early"), ("cancelled", "Cancelled")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions",
                             help_text="Personal subscriber, or the person who bought it for a business")
    business = models.ForeignKey("businesses.Business", on_delete=models.CASCADE, null=True, blank=True, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    reminder_days_sent = models.JSONField(default=list, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "ends_at"])]

    def __str__(self):
        who = self.business.name if self.business_id else str(self.user)
        return f"{self.plan} for {who} ({self.status})"


class PromotionType(models.Model):
    """A paid promotion product. Price, duration and eligibility are set in admin."""
    TARGETS = [("listing", "Advertisement"), ("business", "Business storefront")]
    EFFECTS = [
        ("featured", "Featured advertisement"), ("search_boost", "Search visibility boost"),
        ("category_highlight", "Category highlight"), ("urgent", "Urgent-sale badge"),
        ("homepage", "Homepage placement"),
        ("business_spotlight", "Business spotlight"), ("storefront", "Storefront promotion"),
        ("category_sponsor", "Category sponsorship"), ("ad_package", "Business advertisement package"),
        ("homepage_business", "Homepage business placement"),
    ]
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    target = models.CharField(max_length=10, choices=TARGETS)
    effect = models.CharField(max_length=20, choices=EFFECTS)
    description = models.TextField(blank=True)
    price = models.DecimalField(default=0, **MONEY)
    duration_days = models.PositiveIntegerField(default=7)
    credits_granted = models.PositiveIntegerField(default=0, help_text="For advertisement packages: featured credits given")
    max_active = models.PositiveIntegerField(null=True, blank=True, help_text="Limit on slots running at once (per category for sponsorship)")
    requires_verified_business = models.BooleanField(default=False)
    can_use_credit = models.BooleanField(default=False, help_text="May be paid with one featured credit instead of money")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["target", "sort_order", "price"]

    def __str__(self):
        return self.name


class Promotion(models.Model):
    STATUSES = [("pending", "Awaiting payment"), ("active", "Active"), ("expired", "Expired"),
                ("ended", "Ended early"), ("cancelled", "Cancelled")]
    type = models.ForeignKey(PromotionType, on_delete=models.PROTECT, related_name="promotions")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="promotions_bought")
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, null=True, blank=True, related_name="promotions")
    business = models.ForeignKey("businesses.Business", on_delete=models.CASCADE, null=True, blank=True, related_name="promotions")
    category = models.ForeignKey("categories.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="sponsorships")
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    paid_with_credit = models.BooleanField(default=False)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "ends_at"])]

    def __str__(self):
        return f"{self.type} ({self.status})"


class CreditEntry(models.Model):
    """Featured-credit ledger: every credit given or used is one line, so the
    balance can always be explained. Personal (business empty) or per business."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="credit_entries")
    business = models.ForeignKey("businesses.Business", on_delete=models.CASCADE, null=True, blank=True, related_name="credit_entries")
    change = models.IntegerField()
    reason = models.CharField(max_length=200)
    promotion = models.ForeignKey(Promotion, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Counter(models.Model):
    """Sequential numbers for invoices and receipts, per year."""
    name = models.CharField(max_length=20)
    year = models.PositiveIntegerField()
    value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "year"], name="unique_counter")]


class Invoice(models.Model):
    STATUSES = [("unpaid", "Unpaid"), ("paid", "Paid"), ("cancelled", "Cancelled"),
                ("refunded", "Refunded"), ("reversed", "Reversed")]
    number = models.CharField(max_length=30, unique=True)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="invoices")
    business = models.ForeignKey("businesses.Business", on_delete=models.PROTECT, null=True, blank=True, related_name="invoices")
    status = models.CharField(max_length=10, choices=STATUSES, default="unpaid")
    currency = models.CharField(max_length=3, default="UGX")
    subtotal = models.DecimalField(default=0, **MONEY)
    discount = models.DecimalField(default=0, **MONEY)
    total = models.DecimalField(default=0, **MONEY)
    description = models.CharField(max_length=100)
    issued_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True, help_text="When the paid services were switched on (once only)")

    class Meta:
        ordering = ["-issued_at"]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self):
        return self.number


class InvoiceItem(models.Model):
    KINDS = [("subscription", "Subscription"), ("promotion", "Promotion"), ("advertising", "Banner / custom advertising")]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    kind = models.CharField(max_length=15, choices=KINDS)
    description = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(**MONEY)
    amount = models.DecimalField(**MONEY)
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name="invoice_items")
    promotion = models.ForeignKey(Promotion, on_delete=models.SET_NULL, null=True, blank=True, related_name="invoice_items")


class PaymentAttempt(models.Model):
    """One attempt to pay an invoice.
    Pesapal / Flutterwave: status only ever comes from the provider's verify API, never the browser.
    MTN / Airtel merchant code: the customer submits the transaction ID; ESOKONI staff confirm it."""
    PROVIDERS = [("pesapal", "Pesapal"), ("flutterwave", "Flutterwave"),
                 ("mtn_code", "MTN MoMo merchant code"), ("airtel_code", "Airtel Money merchant code")]
    STATUSES = [("initiated", "Started"), ("pending", "Pending"), ("submitted", "Awaiting staff confirmation"),
                ("completed", "Completed"), ("failed", "Failed"), ("invalid", "Needs review"), ("reversed", "Reversed")]
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="attempts")
    provider = models.CharField(max_length=15, choices=PROVIDERS, default="pesapal")
    customer_reference = models.CharField(max_length=60, blank=True, default="",
                                          help_text="Mobile money transaction ID typed by the customer (merchant code payments)")
    payer_phone = models.CharField(max_length=30, blank=True, default="")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True, default="")
    merchant_reference = models.CharField(max_length=50, unique=True)
    order_tracking_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    redirect_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="initiated")
    amount = models.DecimalField(**MONEY)
    currency = models.CharField(max_length=3, default="UGX")
    payment_method = models.CharField(max_length=40, blank=True)
    payment_account = models.CharField(max_length=60, blank=True)
    confirmation_code = models.CharField(max_length=80, blank=True)
    paid_amount = models.DecimalField(null=True, blank=True, **MONEY)
    raw_status = models.JSONField(default=dict, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["provider", "customer_reference"],
                                               condition=~Q(customer_reference=""),
                                               name="unique_mobile_money_transaction_id")]


class IPNLog(models.Model):
    """Notifications received from payment providers (Pesapal IPN, Flutterwave webhook)."""
    provider = models.CharField(max_length=15, default="pesapal")
    received_at = models.DateTimeField(auto_now_add=True)
    order_tracking_id = models.CharField(max_length=64, blank=True)
    merchant_reference = models.CharField(max_length=50, blank=True)
    notification_type = models.CharField(max_length=30, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    result = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "Payment notification"


class Receipt(models.Model):
    number = models.CharField(max_length=30, unique=True)
    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="receipt")
    attempt = models.ForeignKey(PaymentAttempt, on_delete=models.PROTECT, null=True, blank=True, related_name="receipts")
    amount = models.DecimalField(**MONEY)
    currency = models.CharField(max_length=3, default="UGX")
    payment_method = models.CharField(max_length=40, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.number


class Refund(models.Model):
    KINDS = [("refund", "Refund"), ("reversal", "Reversal (by payment provider)")]
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="refunds")
    attempt = models.ForeignKey(PaymentAttempt, on_delete=models.PROTECT, null=True, blank=True, related_name="refunds")
    kind = models.CharField(max_length=10, choices=KINDS, default="refund")
    amount = models.DecimalField(**MONEY)
    reason = models.CharField(max_length=255)
    ended_services = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)


class FinancialAuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    action = models.CharField(max_length=60)
    invoice = models.ForeignKey(Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit")
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def subject_q(user, business):
    """Filter for records belonging to exactly this personal account or this business."""
    if business is not None:
        return Q(business=business)
    return Q(user=user, business__isnull=True)
