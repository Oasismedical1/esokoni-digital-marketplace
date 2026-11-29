from django.conf import settings
from django.db import models


class Favourite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites")
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="favourited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "listing"], name="unique_favourite")]

    def __str__(self):
        return f"{self.user} likes {self.listing}"


class SavedSearch(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches")
    name = models.CharField(max_length=120)
    params = models.JSONField(default=dict, help_text="Same keys as the listings search, e.g. {'q': 'toyota', 'district': 'soroti'}")
    alerts_enabled = models.BooleanField(default=True)
    FREQUENCIES = [("instant", "As soon as they appear"), ("daily", "Once a day"), ("weekly", "Once a week")]
    frequency = models.CharField(max_length=10, choices=FREQUENCIES, default="instant")
    channels = models.JSONField(default=list, blank=True,
                                help_text="Extra channels for these alerts: email, push (empty = my preferences)")
    last_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "saved searches"

    def __str__(self):
        return f"{self.user}: {self.name}"
