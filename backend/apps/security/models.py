from django.conf import settings
from django.db import models


class StaffTwoFactor(models.Model):
    """Authenticator-app second factor for staff. The secret is stored encrypted."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor")
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_step = models.BigIntegerField(default=0, help_text="Last 30-second step used (stops a code being reused)")
    recovery_hashes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"2FA for {self.user}" + ("" if self.confirmed_at else " (not confirmed)")
