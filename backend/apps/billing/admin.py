from django.contrib import admin, messages

from .models import (CreditEntry, FinancialAuditLog, Invoice, InvoiceItem, IPNLog, PaymentAttempt, Plan, Promotion,
                     PromotionType, Receipt, Refund, Subscription)
from .services import pesapal
from .services import promotions as promo_svc
from .services import reconciliation as pay


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "audience", "subject", "price", "period_days", "max_active_listings", "max_staff",
                    "featured_credits", "is_free", "is_active", "is_public")
    list_editable = ("price", "is_active")
    list_filter = ("audience", "is_active", "is_public")


@admin.register(PromotionType)
class PromotionTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "target", "effect", "price", "duration_days", "max_active", "is_active")
    list_editable = ("price", "is_active")
    list_filter = ("target", "effect", "is_active")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "plan", "user", "business", "status", "starts_at", "ends_at")
    list_filter = ("status", "plan")
    search_fields = ("user__email", "business__name")
    raw_id_fields = ("user", "business")
    readonly_fields = ("created_at",)


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "listing", "business", "category", "status", "starts_at", "ends_at", "paid_with_credit")
    list_filter = ("status", "type")
    raw_id_fields = ("buyer", "listing", "business", "category")
    actions = ["end_now"]

    @admin.action(description="End selected promotions now")
    def end_now(self, request, queryset):
        for p in queryset.filter(status="active"):
            promo_svc.end(p)
        self.message_user(request, "Done.")


class ItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    can_delete = False
    readonly_fields = ("kind", "description", "quantity", "unit_price", "amount", "subscription", "promotion")

    def has_add_permission(self, request, obj=None):
        return False


class AttemptInline(admin.TabularInline):
    model = PaymentAttempt
    extra = 0
    can_delete = False
    fields = ("merchant_reference", "order_tracking_id", "status", "amount", "paid_amount", "payment_method",
              "confirmation_code", "last_checked_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    """Financial records are read-only here. Use the actions; every change is audit-logged."""
    list_display = ("number", "user", "business", "status", "total", "issued_at", "paid_at")
    list_filter = ("status",)
    search_fields = ("number", "user__email", "business__name", "attempts__merchant_reference")
    readonly_fields = ("number", "user", "business", "status", "currency", "subtotal", "discount", "total",
                       "description", "issued_at", "due_at", "paid_at", "fulfilled_at")
    inlines = [ItemInline, AttemptInline]
    actions = ["recheck_with_pesapal", "cancel_unpaid"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Re-check payment status with Pesapal")
    def recheck_with_pesapal(self, request, queryset):
        n = 0
        for inv in queryset:
            for a in inv.attempts.filter(order_tracking_id__isnull=False):
                try:
                    pay.verify(a)
                    n += 1
                except pesapal.PesapalError as exc:
                    self.message_user(request, f"{a.merchant_reference}: {exc}", messages.WARNING)
        self.message_user(request, f"Checked {n} payment(s).")

    @admin.action(description="Cancel selected unpaid invoices")
    def cancel_unpaid(self, request, queryset):
        for inv in queryset.filter(status="unpaid"):
            pay.cancel_invoice(inv, request.user, "Cancelled by staff in admin")
        self.message_user(request, "Done.")


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = ("merchant_reference", "provider", "invoice", "status", "amount", "paid_amount",
                    "customer_reference", "payer_phone", "created_at")
    list_filter = ("status", "provider", "payment_method")
    search_fields = ("merchant_reference", "order_tracking_id", "confirmation_code", "customer_reference",
                     "payer_phone", "invoice__number")
    readonly_fields = [f.name for f in PaymentAttempt._meta.fields]
    actions = ["confirm_full_amount"]

    @admin.action(description="Confirm selected MTN/Airtel merchant-code payments (full amount received)")
    def confirm_full_amount(self, request, queryset):
        done = 0
        for a in queryset.filter(status="submitted"):
            try:
                pay.confirm_merchant_code_payment(a.pk, request.user, a.invoice.total, "Confirmed in admin")
                done += 1
            except pay.PaymentError as exc:
                self.message_user(request, f"{a.merchant_reference}: {exc}", messages.WARNING)
        self.message_user(request, f"Confirmed {done} payment(s). Only do this after checking the merchant statement.")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Receipt)
class ReceiptAdmin(ReadOnlyAdmin):
    list_display = ("number", "invoice", "amount", "payment_method", "issued_at")
    search_fields = ("number", "invoice__number")


@admin.register(Refund)
class RefundAdmin(ReadOnlyAdmin):
    list_display = ("invoice", "kind", "amount", "reason", "recorded_by", "created_at")


@admin.register(IPNLog)
class IPNLogAdmin(ReadOnlyAdmin):
    list_display = ("received_at", "order_tracking_id", "merchant_reference", "notification_type", "result")
    search_fields = ("order_tracking_id", "merchant_reference")


@admin.register(FinancialAuditLog)
class AuditAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "action", "invoice", "actor", "detail")
    list_filter = ("action",)
    search_fields = ("detail", "invoice__number")


@admin.register(CreditEntry)
class CreditEntryAdmin(admin.ModelAdmin):
    list_display = ("user", "business", "change", "reason", "created_at")
    raw_id_fields = ("user", "business", "promotion")
