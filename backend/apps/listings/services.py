"""Listing lifecycle rules in one place, used by the API, admin and commands.

draft -> pending -> published -> (sold | expired | suspended | archived)
            and pending -> rejected -> (edit) -> pending
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.categories.serializers import fields_for_category
from apps.notifications.services import notify

from .models import Listing, ModerationLog, listing_lifetime_days

# Editing these on a published ad sends it back for review.
MATERIAL_FIELDS = {"title", "description", "category", "listing_type"}


class ListingActionError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _check_limit(listing):
    """Package limit on active adverts (Stage 6). Never removes existing adverts."""
    from apps.billing.services.subscriptions import check_listing_limit
    msg = check_listing_limit(listing)
    if msg:
        raise ListingActionError(msg, code="limit_reached")


def _link(listing):
    return f"/listings/{listing.public_reference}"


def _log(listing, action, from_status, actor=None, reason=""):
    ModerationLog.objects.create(listing=listing, action=action, from_status=from_status,
                                 to_status=listing.status, reason=reason, actor=actor)


def notify_savers(listing, title, body, dedupe_key=None):
    """Tell everyone who saved this advert (favourites)."""
    from apps.favourites.models import Favourite
    for fav in Favourite.objects.filter(listing=listing).select_related("user"):
        if fav.user_id != listing.seller_id:
            notify(fav.user, "saved_ad_update", title, body, _link(listing),
                   dedupe_key=f"{dedupe_key}:saver{fav.user_id}" if dedupe_key else None)


def min_photos():
    from apps.administration.services.platform import get
    return int(get("min_photos", getattr(settings, "ESOKONI_MIN_PHOTOS", 1)))


def max_photos(listing=None):
    """Photo limit from the seller's package; the setting is the fallback."""
    if listing is not None:
        from apps.billing.services.subscriptions import photo_limit
        n = photo_limit(listing)
        if n is not None:
            return n
    return getattr(settings, "ESOKONI_MAX_PHOTOS_PER_LISTING", 10)


def missing_required_fields(listing):
    have = {v.field.key for v in listing.field_values.select_related("field") if (v.value or "").strip()}
    return [f.label for f in fields_for_category(listing.category) if f.is_required and f.key not in have]


def _check_business(listing):
    from apps.businesses.models import Business
    from apps.businesses.services import business_can_advertise
    if not listing.business_id:
        return
    # read the business fresh from the database: a copy held in memory may be out of date
    business = Business.objects.filter(pk=listing.business_id).first()
    if not business_can_advertise(business):
        raise ListingActionError("This business is suspended or inactive, so its advertisements cannot go live.")


def _check_account(user):
    from apps.administration.services.accounts import is_restricted
    if is_restricted(user):
        raise ListingActionError("Your account is restricted, so you cannot publish adverts right now. "
                                 "Contact ESOKONI support if you think this is a mistake.", code="restricted")


@transaction.atomic
def submit(listing, actor):
    _check_account(listing.seller)
    _check_business(listing)
    if listing.category.is_prohibited:
        raise ListingActionError("Adverts in this category are not accepted on ESOKONI.", code="prohibited")
    allowed = listing.category.allowed_listing_types or []
    if allowed and listing.listing_type not in allowed:
        raise ListingActionError(f"This category only accepts: {', '.join(allowed)}.", code="listing_type")
    if listing.status not in ("draft", "rejected"):
        raise ListingActionError(f"A {listing.get_status_display().lower()} listing cannot be submitted.")
    if listing.photos.count() < min_photos():
        raise ListingActionError(f"Add at least {min_photos()} photo(s) before submitting.")
    missing = missing_required_fields(listing)
    if missing:
        raise ListingActionError("Fill in the required details: " + ", ".join(missing) + ".")
    _check_limit(listing)
    from apps.administration.services.moderation import auto_check
    auto_check(listing)  # may refuse prohibited items; otherwise only flags for the moderator
    old = listing.status
    listing.submitted_at = timezone.now()
    from apps.administration.services.platform import auto_approve
    if auto_approve():
        listing.status = "published"
        listing.expires_at = None
        listing.published_at = None
        listing.save()
        _log(listing, "approve", old, None, "Auto-approved")
        return listing
    listing.status = "pending"
    listing.save()
    _log(listing, "submit", old, actor)
    notify(listing.seller, "listing_submitted", "Your advertisement is under review",
           f"'{listing.title}' was submitted and will be reviewed shortly.", _link(listing))
    return listing


@transaction.atomic
def approve(listing, actor, reason=""):
    if listing.status not in ("pending", "suspended"):
        raise ListingActionError("Only pending or suspended listings can be approved.")
    _check_business(listing)
    old = listing.status
    listing.status = "published"
    if old == "pending":
        listing.expires_at = None  # fresh 30-day period from approval
        listing.published_at = None
    elif listing.expires_at and listing.expires_at <= timezone.now():
        listing.expires_at = None
    listing.reviewed_by = actor
    listing.reviewed_at = timezone.now()
    listing.review_notes = ""
    listing.expiry_reminder_sent_at = None
    listing.save()
    from .videos import approve_pending_for
    approve_pending_for(listing, actor)
    _log(listing, "approve" if old == "pending" else "reinstate", old, actor, reason)
    notify(listing.seller, "listing_approved", "Your advertisement is live",
           f"'{listing.title}' is now visible to buyers.", _link(listing))
    return listing


@transaction.atomic
def reject(listing, actor, reason):
    if not (reason or "").strip():
        raise ListingActionError("Give a reason so the seller can fix the advertisement.")
    if listing.status != "pending":
        raise ListingActionError("Only pending listings can be rejected.")
    old = listing.status
    listing.status = "rejected"
    listing.review_notes = reason.strip()
    listing.reviewed_by = actor
    listing.reviewed_at = timezone.now()
    listing.save()
    _log(listing, "reject", old, actor, reason)
    notify(listing.seller, "listing_rejected", "Your advertisement needs changes",
           f"'{listing.title}' was not approved: {reason.strip()}", _link(listing))
    return listing


@transaction.atomic
def suspend(listing, actor, reason):
    if not (reason or "").strip():
        raise ListingActionError("A reason is required to suspend a listing.")
    if listing.status not in ("published", "pending"):
        raise ListingActionError("Only published or pending listings can be suspended.")
    old = listing.status
    listing.status = "suspended"
    listing.review_notes = reason.strip()
    listing.reviewed_by = actor
    listing.reviewed_at = timezone.now()
    listing.save()
    _log(listing, "suspend", old, actor, reason)
    notify(listing.seller, "listing_suspended", "Your advertisement was suspended",
           f"'{listing.title}' was suspended: {reason.strip()}", _link(listing))
    if old == "published":
        notify_savers(listing, "A saved advert was removed", f"'{listing.title}' is no longer available.")
    return listing


def mark_sold(listing, actor):
    if listing.status not in ("published", "expired"):
        raise ListingActionError("Only published or expired listings can be marked sold.")
    listing.status = "sold"
    listing.sold_at = timezone.now()
    listing.last_modified_by = actor
    listing.save()
    notify_savers(listing, "A saved advert is sold", f"'{listing.title}' has been marked as sold or unavailable.")
    return listing


def archive(listing, actor):
    if listing.status in ("suspended", "pending"):
        raise ListingActionError("This listing cannot be archived right now.")
    listing.status = "archived"
    listing.last_modified_by = actor
    listing.save()
    return listing


def unpublish(listing, actor):
    """Seller takes a live ad down without deleting it; it returns to draft."""
    if listing.status != "published":
        raise ListingActionError("Only published listings can be unpublished.")
    listing.status = "draft"
    listing.last_modified_by = actor
    listing.save()
    return listing


def renew(listing, actor):
    """Extend a live ad, or bring back an expired one, for another period.
    Content was already approved, so no new review is needed."""
    if listing.status not in ("published", "expired"):
        raise ListingActionError("Only published or expired listings can be renewed.")
    _check_business(listing)
    now = timezone.now()
    days = listing_lifetime_days()
    if listing.status == "published" and listing.expires_at and listing.expires_at > now + timedelta(days=7):
        raise ListingActionError("You can renew within 7 days of the expiry date.")
    if listing.status == "expired":
        _check_limit(listing)
    old = listing.status
    base = listing.expires_at if (listing.status == "published" and listing.expires_at and listing.expires_at > now) else now
    listing.status = "published"
    listing.expires_at = base + timedelta(days=days)
    listing.expiry_reminder_sent_at = None
    listing.last_modified_by = actor
    listing.save()
    if old == "expired":
        _log(listing, "reinstate", old, actor, "Renewed by seller")
    return listing


def after_edit(listing, changed_fields, actor):
    """Called after a seller edit. Material edits on live ads go back to review."""
    if listing.status == "published" and set(changed_fields) & MATERIAL_FIELDS:
        old = listing.status
        listing.status = "pending"
        listing.submitted_at = timezone.now()
        listing.save(update_fields=["status", "submitted_at", "updated_at"])
        _log(listing, "resubmit_after_edit", old, actor, "Changed: " + ", ".join(sorted(set(changed_fields) & MATERIAL_FIELDS)))
    return listing


def expire_due(now=None):
    now = now or timezone.now()
    due = list(Listing.objects.filter(status="published", expires_at__isnull=False, expires_at__lte=now))
    for listing in due:
        listing.status = "expired"
        listing.save(update_fields=["status", "updated_at"])
        _log(listing, "expire", "published", None)
        notify(listing.seller, "listing_expired", "Your advertisement has expired",
               f"'{listing.title}' is no longer visible. Renew it to show it again.", _link(listing))
        notify_savers(listing, "A saved advert has expired", f"'{listing.title}' is no longer listed.")
    return len(due)


def remind_expiring(days_before=None, now=None):
    """Expiry reminders 7 and 3 days before (ESOKONI_EXPIRY_REMINDER_DAYS); the expiry itself is
    announced by expire_due(). Each reminder goes once per advert and expiry date."""
    from django.conf import settings
    now = now or timezone.now()
    schedule = sorted([days_before] if days_before else getattr(settings, "ESOKONI_EXPIRY_REMINDER_DAYS", [7, 3]))
    soon = Listing.objects.filter(status="published", expires_at__gt=now,
                                  expires_at__lte=now + timedelta(days=max(schedule))).select_related("seller")
    count = 0
    for listing in soon:
        left = (listing.expires_at - now).total_seconds() / 86400
        step = next((d for d in schedule if left <= d), None)
        if step is None:
            continue
        day = timezone.localtime(listing.expires_at)
        key = f"listing-expiring:{listing.pk}:{day:%Y%m%d}:{step}"
        n = notify(listing.seller, "listing_expiring", "Your advertisement expires soon",
                   f"'{listing.title}' expires on {day:%d %b %Y}. Renew to keep it visible.",
                   _link(listing), dedupe_key=key)
        notify_savers(listing, "A saved advert expires soon", f"'{listing.title}' expires on {day:%d %b %Y}.",
                      dedupe_key=key)
        if n is None:
            continue  # already reminded (or the seller switched these reminders off)
        listing.expiry_reminder_sent_at = now
        listing.save(update_fields=["expiry_reminder_sent_at", "updated_at"])
        count += 1
    return count
