"""Promotions: eligibility, switching on and off, and keeping display flags in step."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ..models import CreditEntry, Promotion, PromotionType
from .subscriptions import credit_balance, grant_credits

LISTING_FLAGS = {"featured": "is_featured", "search_boost": "is_boosted", "category_highlight": "is_highlighted",
                 "urgent": "is_urgent", "homepage": "on_homepage"}
BUSINESS_FLAGS = {"business_spotlight": "is_spotlight", "storefront": "is_promoted", "homepage_business": "on_homepage"}


class PromotionError(Exception):
    pass


def refresh_listing_flags(listing):
    if listing is None:
        return
    now = timezone.now()
    effects = set(Promotion.objects.filter(listing=listing, status="active", ends_at__gt=now)
                  .values_list("type__effect", flat=True))
    changed = []
    for effect, field in LISTING_FLAGS.items():
        val = effect in effects
        if getattr(listing, field) != val:
            setattr(listing, field, val)
            changed.append(field)
    if changed:
        listing.save(update_fields=changed + ["updated_at"])


def refresh_business_flags(business):
    if business is None:
        return
    now = timezone.now()
    effects = set(Promotion.objects.filter(business=business, status="active", ends_at__gt=now)
                  .values_list("type__effect", flat=True))
    changed = []
    for effect, field in BUSINESS_FLAGS.items():
        val = effect in effects
        if getattr(business, field) != val:
            setattr(business, field, val)
            changed.append(field)
    if changed:
        business.save(update_fields=changed + ["updated_at"])


def check_eligibility(user, ptype, listing=None, business=None, category=None):
    """Raises PromotionError with a clear message if the purchase is not allowed."""
    from apps.businesses.models import BusinessStatus
    from apps.businesses.permissions import can_manage_business
    from apps.listings.views import managed_business_ids
    if not ptype.is_active:
        raise PromotionError("This promotion is not available.")
    if ptype.target == "listing":
        if listing is None:
            raise PromotionError("Choose the advert to promote.")
        own = listing.seller_id == user.id or (listing.business_id and listing.business_id in managed_business_ids(user))
        if not own:
            raise PromotionError("You can only promote your own adverts.")
        if not listing.is_live:
            raise PromotionError("Only live (published) adverts can be promoted.")
        if ptype.effect == "category_highlight" and category is None:
            category = listing.category
    else:
        if business is None:
            raise PromotionError("Choose the business to promote.")
        if not (business.owner_id == user.id or can_manage_business(business, user)):
            raise PromotionError("Only the owner or a business admin can buy business promotions.")
        if not business.is_active or business.status in (BusinessStatus.SUSPENDED, BusinessStatus.REJECTED):
            raise PromotionError("This business cannot be promoted right now.")
        if ptype.requires_verified_business and business.status != BusinessStatus.VERIFIED:
            raise PromotionError("This promotion is for verified businesses only.")
        if ptype.effect == "category_sponsor" and category is None:
            raise PromotionError("Choose the category to sponsor.")
    now = timezone.now()
    running = Promotion.objects.filter(type=ptype, status="active", ends_at__gt=now)
    if ptype.max_active is not None:
        slots = running.filter(category=category) if ptype.effect == "category_sponsor" else running
        if slots.count() >= ptype.max_active:
            raise PromotionError("All places for this promotion are taken right now. Please try again later.")
    return category


@transaction.atomic
def activate(promo, now=None):
    """Switch on a paid (or credit-paid) promotion. Buying the same promotion again for
    the same advert/business adds time after the current one ends."""
    if promo.status == "active":
        return promo
    now = now or timezone.now()
    t = promo.type
    same = (Promotion.objects.filter(type__effect=t.effect, status="active", ends_at__gt=now,
                                     listing=promo.listing, business=promo.business, category=promo.category)
            .exclude(pk=promo.pk).order_by("-ends_at").first())
    start = same.ends_at if same else now
    promo.starts_at = start
    promo.ends_at = start + timedelta(days=t.duration_days)
    promo.status = "active"
    promo.save()
    if t.credits_granted:
        grant_credits(promo.buyer if not promo.business_id else promo.business.owner, promo.business,
                      t.credits_granted, f"{t.name}")
    refresh_listing_flags(promo.listing)
    refresh_business_flags(promo.business)
    _tell(promo, "promotion_activated", f"{t.name} is active",
          f"Running until {timezone.localtime(promo.ends_at):%d %b %Y}.")
    return promo


def _tell(promo, kind, title, body):
    from apps.notifications.services import notify
    what = promo.listing.title if promo.listing_id else (promo.business.name if promo.business_id else "")
    link = (f"/listings/{promo.listing.public_reference}" if promo.listing_id else
            f"/businesses/{promo.business_id}" if promo.business_id else "/billing/promotions")
    notify(promo.buyer, kind, title + (f": {what}" if what else ""), body, link,
           dedupe_key=f"{kind}:{promo.pk}:{promo.ends_at:%Y%m%d%H%M}" if promo.ends_at else None)


@transaction.atomic
def pay_with_credit(user, promo):
    t = promo.type
    if not t.can_use_credit:
        raise PromotionError("This promotion cannot be paid with credits.")
    business = promo.listing.business if promo.listing_id and promo.listing.business_id else None
    owner = business.owner if business else user
    if credit_balance(owner, business) < 1:
        raise PromotionError("You have no featured credits left.")
    promo.paid_with_credit = True
    promo.save(update_fields=["paid_with_credit"])
    CreditEntry.objects.create(user=owner, business=business, change=-1, reason=f"Used for {t.name}", promotion=promo)
    return activate(promo)


def end(promo, status="ended"):
    promo.status = status
    if promo.ends_at is None or promo.ends_at > timezone.now():
        promo.ends_at = timezone.now()
    promo.save(update_fields=["status", "ends_at"])
    refresh_listing_flags(promo.listing)
    refresh_business_flags(promo.business)


def expire_due(now=None):
    now = now or timezone.now()
    n = 0
    for promo in Promotion.objects.filter(status="active", ends_at__lte=now).select_related("listing", "business"):
        promo.status = "expired"
        promo.save(update_fields=["status"])
        refresh_listing_flags(promo.listing)
        refresh_business_flags(promo.business)
        _tell(promo, "promotion_completed", f"{promo.type.name} has ended",
              "Thank you for promoting on ESOKONI. You can buy it again at any time.")
        n += 1
    return n
