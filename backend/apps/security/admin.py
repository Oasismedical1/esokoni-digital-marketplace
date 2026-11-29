from django.contrib import admin

from .models import StaffTwoFactor


@admin.register(StaffTwoFactor)
class StaffTwoFactorAdmin(admin.ModelAdmin):
    list_display = ("user", "confirmed_at", "last_used_at")
    search_fields = ("user__email",)
    exclude = ("secret_encrypted", "recovery_hashes")
    readonly_fields = ("user", "confirmed_at", "last_used_at", "created_at")
    # Deleting the row is how an administrator resets a lost phone.
