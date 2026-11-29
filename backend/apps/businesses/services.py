"""What happens to a business's ads when its status changes."""
from django.utils import timezone

from apps.listings.models import Listing, ModerationLog
from apps.notifications.services import notify

BUSINESS_HOLD = "[Business suspended]"


def hold_business_listings(business, actor, reason=""):
    """Suspending a business takes its live and pending ads down too."""
    count = 0
    for listing in Listing.objects.filter(business=business, status__in=["published", "pending"]):
        old = listing.status
        note = f"{BUSINESS_HOLD} (was {old}) {reason}".strip()
        listing.status = "suspended"
        listing.review_notes = note
        listing.reviewed_by = actor
        listing.reviewed_at = timezone.now()
        listing.save(update_fields=["status", "review_notes", "reviewed_by", "reviewed_at", "updated_at"])
        ModerationLog.objects.create(listing=listing, action="suspend", from_status=old, to_status="suspended",
                                     reason=note, actor=actor)
        count += 1
    notify(business.owner, "business", f"{business.name} has been suspended",
           (f"Reason: {reason}. " if reason else "") + f"{count} advertisement(s) were taken down.",
           f"/businesses/{business.id}")
    return count


def release_business_listings(business, actor):
    """Reinstating a business brings back only the ads that were taken down
    because of the business suspension (not ads suspended on their own)."""
    now = timezone.now()
    count = 0
    for listing in Listing.objects.filter(business=business, status="suspended",
                                          review_notes__startswith=BUSINESS_HOLD):
        if "(was pending)" in listing.review_notes:
            listing.status = "pending"  # was never approved: goes back to the review queue
        else:
            expired = listing.expires_at is not None and listing.expires_at <= now
            listing.status = "expired" if expired else "published"
        listing.review_notes = ""
        listing.save(update_fields=["status", "review_notes", "updated_at"])
        ModerationLog.objects.create(listing=listing, action="reinstate", from_status="suspended",
                                     to_status=listing.status, reason="Business reinstated", actor=actor)
        count += 1
    return count


def business_can_advertise(business):
    from .models import BusinessStatus
    return business is None or (business.is_active and business.status not in (BusinessStatus.SUSPENDED, BusinessStatus.REJECTED))
