"""Automated checks on submitted adverts, moderator decisions and appeals."""
import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.listings import services as listing_services
from apps.listings.models import Listing, ListingImage
from apps.notifications.services import notify

from ..models import ListingAppeal, ListingFlag, ProhibitedTerm

REJECTION_REASONS = {
    "misleading": "Misleading description",
    "wrong_price": "Incorrect price",
    "duplicate": "Duplicate advertisement",
    "photos": "Inadequate photographs",
    "suspicious_seller": "Suspicious seller",
    "prohibited": "Prohibited product or service",
    "fraud": "Suspected fraud",
    "wrong_category": "Incorrect category",
    "missing_info": "Missing mandatory information",
    "other": "Other",
}
BURST_COUNT = 10        # adverts submitted by one seller ...
BURST_HOURS = 1         # ... within this many hours


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _flag(listing, kind, detail, related=None):
    if not ListingFlag.objects.filter(listing=listing, kind=kind, is_resolved=False, related_listing=related).exists():
        ListingFlag.objects.create(listing=listing, kind=kind, detail=detail[:255], related_listing=related)


def auto_check(listing):
    """Runs when an advert is submitted. Raises ListingActionError for blocked words;
    otherwise records flags for the moderator (flags are warnings, not verdicts)."""
    text = f" {_norm(listing.title)} {_norm(listing.description)} "
    for t in ProhibitedTerm.objects.filter(is_active=True):
        if f" {_norm(t.term)} " in text:
            if t.action == "block":
                raise listing_services.ListingActionError(
                    "This advert mentions something that cannot be advertised on ESOKONI"
                    + (f" ({t.reason})" if t.reason else "") + ".", code="prohibited")
            _flag(listing, "prohibited_term", f"Contains '{t.term}'")

    title = _norm(listing.title)
    since = timezone.now() - timedelta(days=60)
    for other in (Listing.objects.filter(seller=listing.seller, status__in=["pending", "published"], created_at__gte=since)
                  .exclude(pk=listing.pk).only("id", "title", "public_reference")):
        if _norm(other.title) == title:
            _flag(listing, "duplicate_title", f"Same title as {other.public_reference}", other)

    hashes = [h for h in listing.photos.values_list("phash", flat=True) if h]
    if hashes:
        for img in (ListingImage.objects.filter(phash__in=hashes).exclude(listing__seller=listing.seller)
                    .select_related("listing")[:5]):
            _flag(listing, "duplicate_photo", f"Photo also in {img.listing.public_reference}", img.listing)

    recent = Listing.objects.filter(seller=listing.seller, submitted_at__gte=timezone.now() - timedelta(hours=BURST_HOURS)).count()
    if recent >= BURST_COUNT:
        _flag(listing, "burst", f"{recent} adverts submitted in the last {BURST_HOURS} hour(s)")


def reject_with_reason(listing, actor, reason_code, note=""):
    label = REJECTION_REASONS.get(reason_code)
    if not label:
        raise listing_services.ListingActionError("Choose a rejection reason: " + ", ".join(REJECTION_REASONS))
    text = label + (f": {note.strip()}" if note and note.strip() else "")
    return listing_services.reject(listing, actor, text)


# ---------------- appeals ----------------

class AppealError(Exception):
    pass


def open_appeal(listing, seller, message):
    if listing.seller_id != seller.id:
        raise AppealError("You can only appeal decisions on your own adverts.")
    if listing.status not in ("rejected", "suspended"):
        raise AppealError("Only rejected or suspended adverts can be appealed.")
    if len((message or "").strip()) < 10:
        raise AppealError("Explain why the decision should be changed.")
    if ListingAppeal.objects.filter(listing=listing, status="open").exists():
        raise AppealError("An appeal for this advert is already being reviewed.")
    return ListingAppeal.objects.create(listing=listing, seller=seller, decision_appealed=listing.status,
                                        message=message.strip())


@transaction.atomic
def decide_appeal(appeal, actor, accept, note):
    if appeal.status != "open":
        raise AppealError("This appeal has already been decided.")
    if not (note or "").strip():
        raise AppealError("Give a short explanation for the seller.")
    listing = appeal.listing
    appeal.status = "accepted" if accept else "declined"
    appeal.decided_by = actor
    appeal.decision_note = note.strip()
    appeal.decided_at = timezone.now()
    appeal.save()
    if accept:
        if listing.status == "rejected":
            # back into the queue for a fresh review
            old = listing.status
            listing.status = "pending"
            listing.submitted_at = timezone.now()
            listing.review_notes = ""
            listing.save(update_fields=["status", "submitted_at", "review_notes", "updated_at"])
            listing_services._log(listing, "submit", old, actor, f"Appeal accepted: {note.strip()}")
        elif listing.status == "suspended":
            listing_services.approve(listing, actor, f"Appeal accepted: {note.strip()}")
    notify(appeal.seller, "moderation", f"Appeal {'accepted' if accept else 'declined'}: {listing.title}",
           note.strip(), f"/my/listings/{listing.public_reference}")
    return appeal
