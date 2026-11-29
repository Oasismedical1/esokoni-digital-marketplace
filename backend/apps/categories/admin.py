from django.contrib import admin
from .models import Category, CategoryField

class CategoryFieldInline(admin.TabularInline):
    model = CategoryField
    extra = 1

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active", "sort_order")
    list_filter = ("is_active", "parent")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    inlines = [CategoryFieldInline]

@admin.register(CategoryField)
class CategoryFieldAdmin(admin.ModelAdmin):
    list_display = ("label", "category", "field_type", "is_required")
    list_filter = ("field_type", "is_required", "category")
    search_fields = ("label", "key")
