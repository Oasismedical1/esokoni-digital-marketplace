from django.contrib import admin

from .models import BlockedUser, RecentlyViewed


@admin.register(BlockedUser)
class BlockedUserAdmin(admin.ModelAdmin):
    list_display = ("blocker", "blocked", "created_at")
    raw_id_fields = ("blocker", "blocked")


@admin.register(RecentlyViewed)
class RecentlyViewedAdmin(admin.ModelAdmin):
    list_display = ("user", "listing", "viewed_at")
    raw_id_fields = ("user", "listing")
