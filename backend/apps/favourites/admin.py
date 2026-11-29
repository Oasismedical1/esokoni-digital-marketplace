from django.contrib import admin

from .models import Favourite, SavedSearch


@admin.register(Favourite)
class FavouriteAdmin(admin.ModelAdmin):
    list_display = ("user", "listing", "created_at")
    raw_id_fields = ("user", "listing")


@admin.register(SavedSearch)
class SavedSearchAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "alerts_enabled", "last_checked_at")
    list_filter = ("alerts_enabled",)
    raw_id_fields = ("user",)
