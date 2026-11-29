from django.contrib import admin

from .models import Order, OrderEvent, OrderSettings, SellerReview


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    fields = ["kind", "actor", "note", "created_at"]
    readonly_fields = fields
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["reference", "title", "quantity", "status", "fulfilment", "buyer", "seller", "created_at"]
    list_filter = ["status", "fulfilment", "created_at"]
    search_fields = ["reference", "title", "buyer__email", "seller__email", "phone"]
    raw_id_fields = ["listing", "business", "buyer", "seller", "conversation", "district"]
    readonly_fields = ["reference", "created_at", "updated_at", "accepted_at", "ready_at", "delivered_at",
                       "completed_at", "closed_at", "stock_taken"]
    inlines = [OrderEventInline]


@admin.register(OrderSettings)
class OrderSettingsAdmin(admin.ModelAdmin):
    list_display = ["listing", "accepts_orders", "pickup", "delivery", "delivery_fee", "updated_at"]
    list_filter = ["accepts_orders", "pickup", "delivery"]
    raw_id_fields = ["listing"]


@admin.register(SellerReview)
class SellerReviewAdmin(admin.ModelAdmin):
    list_display = ["seller", "rating", "comment", "buyer", "is_hidden", "created_at"]
    list_filter = ["rating", "is_hidden"]
    list_editable = ["is_hidden"]
    search_fields = ["seller__email", "buyer__email", "comment", "order__reference"]
    raw_id_fields = ["order", "seller", "buyer"]
