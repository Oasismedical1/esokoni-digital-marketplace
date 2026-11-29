from django.contrib import admin, messages
from django.utils import timezone

from . import services
from .models import Listing, ListingImage, ModerationLog
from apps.categories.models import CategoryFieldValue


class ListingImageInline(admin.TabularInline):
    model = ListingImage
    extra = 0
    fields = ("image", "thumbnail", "caption", "is_primary", "sort_order")


class FieldValueInline(admin.TabularInline):
    model = CategoryFieldValue
    extra = 0
    autocomplete_fields = ("field",)


class ModerationLogInline(admin.TabularInline):
    model = ModerationLog
    extra = 0
    can_delete = False
    readonly_fields = ("action", "from_status", "to_status", "reason", "actor", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("public_reference", "title", "seller", "category", "price", "status", "district", "is_featured", "submitted_at", "expires_at")
    list_filter = ("status", "listing_type", "condition", "category", "district", "is_featured")
    search_fields = ("title", "public_reference", "description", "seller__email")
    autocomplete_fields = ("seller", "category", "district", "town", "locality", "reviewed_by")
    inlines = [FieldValueInline, ListingImageInline, ModerationLogInline]
    readonly_fields = ("public_reference", "views_count", "submitted_at", "published_at", "sold_at", "created_at", "updated_at")
    actions = ["approve", "reject", "suspend"]
    fieldsets = (
        ("Basic", {"fields": ("title", "description", "seller", "business", "category", "listing_type", "condition", "quantity")}),
        ("Advertiser", {"fields": ("advertiser_role", "authorisation_note")}),
        ("Price", {"fields": ("price", "currency", "negotiable")}),
        ("Location", {"fields": ("district", "town", "locality", "location_text")}),
        ("Display", {"fields": ("is_featured", "views_count", "expires_at")}),
        ("Moderation", {"fields": ("status", "review_notes", "reviewed_by", "reviewed_at", "public_reference",
                                   "submitted_at", "published_at", "sold_at", "created_at", "updated_at")}),
    )
    raw_id_fields = ("business",)

    def _bulk(self, request, queryset, fn, reason=""):
        done, failed = 0, []
        for listing in queryset:
            try:
                fn(listing, request.user, reason) if reason else fn(listing, request.user)
                done += 1
            except services.ListingActionError as exc:
                failed.append(f"{listing.public_reference}: {exc}")
        if done:
            self.message_user(request, f"{done} listing(s) updated.")
        for msg in failed[:10]:
            self.message_user(request, msg, level=messages.WARNING)

    @admin.action(description="Approve selected (publish)")
    def approve(self, request, queryset):
        self._bulk(request, queryset, services.approve)

    @admin.action(description="Reject selected (reason: 'Does not meet listing rules')")
    def reject(self, request, queryset):
        self._bulk(request, queryset, services.reject, "Does not meet listing rules. Open the listing for details.")

    @admin.action(description="Suspend selected (reason: 'Suspended by administrator')")
    def suspend(self, request, queryset):
        self._bulk(request, queryset, services.suspend, "Suspended by administrator.")


@admin.register(ListingImage)
class ListingImageAdmin(admin.ModelAdmin):
    list_display = ("listing", "is_primary", "sort_order", "created_at")
    list_filter = ("is_primary",)
    autocomplete_fields = ("listing",)


@admin.register(ModerationLog)
class ModerationLogAdmin(admin.ModelAdmin):
    list_display = ("listing", "action", "from_status", "to_status", "actor", "created_at")
    list_filter = ("action",)
    search_fields = ("listing__public_reference", "listing__title", "reason")
    readonly_fields = [f.name for f in ModerationLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
