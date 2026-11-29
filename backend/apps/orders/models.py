import secrets
import string

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def _gen_ref():
    alphabet = string.ascii_uppercase + string.digits
    return "ORD-" + "".join(secrets.choice(alphabet) for _ in range(6))


class OrderSettings(models.Model):
    """Whether an advert takes online orders, and how the seller hands the goods over."""
    listing = models.OneToOneField("listings.Listing", on_delete=models.CASCADE, related_name="order_settings")
    accepts_orders = models.BooleanField(default=False)
    pickup = models.BooleanField(default=True, help_text="Buyer collects from the seller")
    delivery = models.BooleanField(default=False, help_text="Seller delivers")
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                       help_text="Empty = agreed with the buyer; 0 = free delivery")
    delivery_areas = models.CharField(max_length=255, blank=True, help_text="e.g. Soroti City and Serere")
    max_per_order = models.PositiveIntegerField(default=10, validators=[MinValueValidator(1), MaxValueValidator(1000)])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "order settings"

    def __str__(self):
        return f"Order settings for {self.listing_id}"


class Order(models.Model):
    STATUSES = [
        ("new", "Waiting for the seller"),
        ("accepted", "Accepted"),
        ("ready", "Ready"),
        ("delivered", "Handed over"),
        ("completed", "Received"),
        ("declined", "Declined"),
        ("cancelled", "Cancelled"),
    ]
    OPEN = ("new", "accepted", "ready", "delivered")
    FULFILMENT = [("pickup", "Pickup"), ("delivery", "Delivery")]

    reference = models.CharField(max_length=16, unique=True, blank=True)
    listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    business = models.ForeignKey("businesses.Business", on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders_placed")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders_received")
    conversation = models.ForeignKey("messaging.Conversation", on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")

    # copied from the advert when ordered, so later edits do not change the order
    title = models.CharField(max_length=180)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="UGX")
    quantity = models.PositiveIntegerField(default=1)
    fulfilment = models.CharField(max_length=10, choices=FULFILMENT, default="pickup")
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    district = models.ForeignKey("locations.District", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=20)
    note = models.TextField(blank=True, max_length=1000)

    status = models.CharField(max_length=10, choices=STATUSES, default="new", db_index=True)
    decline_reason = models.CharField(max_length=255, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    stock_taken = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["seller", "status"]), models.Index(fields=["buyer", "status"])]

    def __str__(self):
        return self.reference

    @property
    def subtotal(self):
        return None if self.unit_price is None else self.unit_price * self.quantity

    @property
    def total(self):
        if self.unit_price is None:
            return None
        fee = self.delivery_fee if (self.fulfilment == "delivery" and self.delivery_fee) else 0
        return self.subtotal + fee

    @property
    def is_open(self):
        return self.status in self.OPEN

    def save(self, *args, **kwargs):
        if not self.reference:
            ref = _gen_ref()
            while Order.objects.filter(reference=ref).exists():
                ref = _gen_ref()
            self.reference = ref
        super().save(*args, **kwargs)


class OrderEvent(models.Model):
    """Each step of an order. The matching chat message carries the order card."""
    KINDS = [("placed", "Order placed"), ("accepted", "Accepted"), ("declined", "Declined"), ("ready", "Ready"),
             ("delivered", "Handed over"), ("completed", "Received"), ("cancelled", "Cancelled"),
             ("expired", "Closed - no answer")]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=12, choices=KINDS)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    message = models.OneToOneField("messaging.Message", on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="order_event")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.order_id}: {self.kind}"


class SellerReview(models.Model):
    """One rating per received order. Staff can hide a review that breaks the rules."""
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="review")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_received")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_written")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.CharField(max_length=500, blank=True)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rating}* for {self.seller_id}"
