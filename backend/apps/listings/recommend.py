"""Simple, explainable recommendations (no machine learning yet)."""
from decimal import Decimal

from django.db.models import Count, Q

from .models import Listing

CARD = ("category", "district", "town", "locality", "seller", "business")


def _price_band(price):
    if price is None:
        return None
    p = Decimal(price)
    return p * Decimal("0.7"), p * Decimal("1.3")


def similar_listings(listing, limit=8):
    """Same category first. Each candidate gets points for: matching details
    (make, model, brand...), price within 30%, same district, same business."""
    values = {v.field_id: v.value.lower() for v in listing.field_values.all()}
    pool = (Listing.objects.live().filter(category=listing.category).exclude(pk=listing.pk)
            .select_related(*CARD).prefetch_related("photos", "field_values")[:200])
    band = _price_band(listing.price)
    scored = []
    for c in pool:
        score = 0
        for v in c.field_values.all():
            if values.get(v.field_id) and values[v.field_id] == v.value.lower():
                score += 3
        if band and c.price is not None and band[0] <= c.price <= band[1]:
            score += 2
        if listing.district_id and c.district_id == listing.district_id:
            score += 2
        if listing.business_id and c.business_id == listing.business_id:
            score += 1
        if c.is_featured:
            score += 1
        scored.append((score, c.published_at, c))
    scored.sort(key=lambda t: (t[0], t[1].timestamp() if t[1] else 0), reverse=True)
    items = [c for _, _, c in scored[:limit]]
    if len(items) < limit and listing.category.parent_id:  # top up from sister categories
        more = (Listing.objects.live().filter(category__parent_id=listing.category.parent_id)
                .exclude(pk__in=[listing.pk] + [i.pk for i in items]).select_related(*CARD)
                .prefetch_related("photos").order_by("-is_featured", "-published_at")[: limit - len(items)])
        items += list(more)
    return items


def recommended_for(user, limit=12):
    """Based on what the user viewed and saved, and their chosen interests."""
    from apps.buyers.models import RecentlyViewed
    from apps.favourites.models import Favourite
    cat_ids, district_ids = set(), set()
    seen = list(RecentlyViewed.objects.filter(user=user).select_related("listing")[:30])
    for rv in seen:
        cat_ids.add(rv.listing.category_id)
        if rv.listing.district_id:
            district_ids.add(rv.listing.district_id)
    for f in Favourite.objects.filter(user=user).select_related("listing")[:30]:
        cat_ids.add(f.listing.category_id)
    profile = getattr(user, "esokoni_profile", None)
    if profile is not None:
        cat_ids.update(profile.preferred_categories.values_list("id", flat=True))
        if profile.location_district_id:
            district_ids.add(profile.location_district_id)
    if not cat_ids:
        return []
    from apps.categories.serializers import descendant_ids
    from apps.categories.models import Category
    all_cats = set()
    for c in Category.objects.filter(id__in=cat_ids):
        all_cats.update(descendant_ids(c))
    exclude = [rv.listing_id for rv in seen] + list(Favourite.objects.filter(user=user).values_list("listing_id", flat=True))
    qs = (Listing.objects.live().filter(category_id__in=all_cats).exclude(pk__in=exclude).exclude(seller=user)
          .select_related(*CARD).prefetch_related("photos"))
    near = list(qs.filter(district_id__in=district_ids).order_by("-is_featured", "-published_at")[:limit]) if district_ids else []
    if len(near) < limit:
        near += list(qs.exclude(pk__in=[l.pk for l in near]).order_by("-is_featured", "-published_at")[: limit - len(near)])
    return near
