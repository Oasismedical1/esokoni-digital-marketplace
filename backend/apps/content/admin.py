from django.contrib import admin

from .models import Banner, Page


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title", "placement", "is_active", "starts_at", "ends_at", "sort_order")
    list_filter = ("placement", "is_active")


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "is_published", "show_in_footer", "sort_order")
    prepopulated_fields = {"slug": ("title",)}
