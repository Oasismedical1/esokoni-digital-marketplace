from rest_framework import serializers

from .models import CreditEntry, Invoice, InvoiceItem, PaymentAttempt, Plan, Promotion, PromotionType, Receipt, Subscription


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["code", "name", "audience", "subject", "description", "features", "price", "currency", "period_days",
                  "is_free", "max_active_listings", "max_photos_per_listing", "max_staff", "featured_credits",
                  "promotion_discount_percent"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True, default=None)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Subscription
        fields = ["id", "plan", "business", "business_name", "status", "status_display", "starts_at", "ends_at", "created_at"]


class PromotionTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromotionType
        fields = ["code", "name", "target", "effect", "description", "price", "duration_days", "credits_granted",
                  "requires_verified_business", "can_use_credit"]


class PromotionSerializer(serializers.ModelSerializer):
    type = PromotionTypeSerializer(read_only=True)
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True, default=None)
    business_name = serializers.CharField(source="business.name", read_only=True, default=None)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Promotion
        fields = ["id", "type", "status", "listing_reference", "business", "business_name", "category", "category_name",
                  "paid_with_credit", "starts_at", "ends_at", "created_at"]


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ["kind", "description", "quantity", "unit_price", "amount"]


class ReceiptSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)

    class Meta:
        model = Receipt
        fields = ["number", "invoice_number", "amount", "currency", "payment_method", "issued_at"]


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True, default=None)
    receipt = serializers.SerializerMethodField()
    latest_payment = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = ["number", "description", "status", "status_display", "currency", "subtotal", "discount", "total",
                  "business", "business_name", "issued_at", "due_at", "paid_at", "items", "receipt", "latest_payment"]

    def get_receipt(self, obj):
        r = getattr(obj, "receipt", None)
        return ReceiptSerializer(r).data if r else None

    def get_latest_payment(self, obj):
        a = obj.attempts.order_by("-created_at").first()
        if not a:
            return None
        return {"reference": a.merchant_reference, "status": a.status, "method": a.payment_method,
                "created_at": a.created_at}


class CreditEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditEntry
        fields = ["change", "reason", "created_at"]
