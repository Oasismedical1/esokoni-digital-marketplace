from django.conf import settings
from django.db import models


class RecentlyViewed(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recently_viewed")
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="+")
    viewed_at = models.DateTimeField()

    class Meta:
        ordering = ["-viewed_at"]
        constraints = [models.UniqueConstraint(fields=["user", "listing"], name="unique_recently_viewed")]
        indexes = [models.Index(fields=["user", "-viewed_at"])]
        verbose_name_plural = "recently viewed"


class BlockedUser(models.Model):
    """A user who blocked another: the blocked person can no longer send them
    enquiries or messages."""
    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocking")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["blocker", "blocked"], name="unique_block")]


def is_blocked(sender, recipient):
    """True if either person has blocked the other."""
    if not sender or not recipient or not getattr(sender, "pk", None) or not getattr(recipient, "pk", None):
        return False
    return BlockedUser.objects.filter(
        models.Q(blocker=recipient, blocked=sender) | models.Q(blocker=sender, blocked=recipient)).exists()


KEEP_HISTORY = 100


def record_view(user, listing):
    from django.utils import timezone
    if not user or not user.is_authenticated or listing.seller_id == user.id:
        return
    RecentlyViewed.objects.update_or_create(user=user, listing=listing, defaults={"viewed_at": timezone.now()})
    old = RecentlyViewed.objects.filter(user=user).order_by("-viewed_at").values_list("pk", flat=True)[KEEP_HISTORY:]
    if old:
        RecentlyViewed.objects.filter(pk__in=list(old)).delete()
