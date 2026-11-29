from datetime import timedelta

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.businesses.models import Business, BusinessStatus
from apps.categories.models import Category
from apps.categories.serializers import descendant_ids, fields_for_category
from apps.listings.filters import apply_filters, search_words
from apps.listings.models import Listing
from apps.listings.recommend import recommended_for
from apps.listings.serializers import ListingCardSerializer

CARD = ("category", "district", "town", "locality", "seller", "business")
SEARCH_EXAMPLES = ["Land for sale in Soroti", "Toyota Premio", "Samsung television", "Dairy cows",
                   "Rental houses", "Agricultural machinery"]


def _live():
    return Listing.objects.live().select_related(*CARD).prefetch_related("photos")


def _cards(request, items):
    return ListingCardSerializer(items, many=True, context={"request": request}).data


def _category_counts():
    """Live advert count per category, including sub-categories."""
    direct = dict(Listing.objects.live().order_by().values_list("category_id").annotate(n=Count("id")))
    cats = list(Category.objects.filter(is_active=True).order_by("sort_order", "name"))
    children = {}
    for c in cats:
        children.setdefault(c.parent_id, []).append(c)

    def total(c):
        return direct.get(c.id, 0) + sum(total(k) for k in children.get(c.id, []))

    def node(c):
        return {"id": c.id, "name": c.name, "slug": c.slug, "icon": c.icon, "count": total(c),
                "children": [node(k) for k in children.get(c.id, [])]}

    ids = {c.id for c in cats}
    return [node(c) for c in cats if c.parent_id is None or c.parent_id not in ids]


def _banners(request):
    from apps.content.views import banners_for
    return {"hero": banners_for("home_hero", request), "middle": banners_for("home_middle", request),
            "notice": banners_for("site_notice", request, limit=1)}


@api_view(["GET"])
@permission_classes([AllowAny])
def home(request):
    """Everything the homepage needs in one call. Optional ?district=<id or slug>."""
    user = request.user if request.user.is_authenticated else None
    district = request.query_params.get("district")
    if not district and user is not None:
        profile = getattr(user, "esokoni_profile", None)
        district = str(profile.location_district_id) if profile and profile.location_district_id else None

    live = _live()
    placed = list(live.filter(on_homepage=True).order_by("?")[:8])  # paid homepage placement
    featured = placed + list(live.filter(is_featured=True).exclude(pk__in=[l.pk for l in placed])
                             .order_by("?")[: max(0, 8 - len(placed))])
    recent = list(live.order_by("-published_at")[:12])
    month_ago = timezone.now() - timedelta(days=30)
    popular = list(live.filter(published_at__gte=month_ago).order_by("-views_count", "-published_at")[:8])

    businesses = Business.objects.filter(is_active=True, status=BusinessStatus.VERIFIED)
    if district:
        local = businesses.filter(district_id=district) if str(district).isdigit() else businesses.filter(district__slug=district)
        businesses = local if local.exists() else businesses
    paid = list(Business.objects.filter(is_active=True, status=BusinessStatus.VERIFIED, on_homepage=True)
                .select_related("district").order_by("?")[:8])
    rest = list(businesses.exclude(pk__in=[b.pk for b in paid]).select_related("district")
                .order_by("-is_spotlight", "?")[: max(0, 8 - len(paid))])
    biz = [{"id": b.id, "name": b.name, "slug": b.slug, "business_type": b.get_business_type_display(),
            "district": b.district.name if b.district else "", "spotlight": b.is_spotlight or b.on_homepage,
            "logo": request.build_absolute_uri(b.logo.url) if b.logo else None}
           for b in paid + rest]

    data = {
        "search_placeholder": "What are you looking for today?",
        "search_examples": SEARCH_EXAMPLES,
        "categories": _category_counts(),
        "featured": _cards(request, featured),
        "recent": _cards(request, recent),
        "popular": _cards(request, popular),
        "businesses_near_you": biz,
        "recommended": [],
        "recently_viewed": [],
        "banners": _banners(request),
    }
    if user is not None:
        data["recommended"] = _cards(request, recommended_for(user, limit=12))
        from apps.buyers.models import RecentlyViewed
        ids = list(RecentlyViewed.objects.filter(user=user).values_list("listing_id", flat=True)[:12])
        by_id = {l.id: l for l in _live().filter(id__in=ids)}
        data["recently_viewed"] = _cards(request, [by_id[i] for i in ids if i in by_id])
    return Response(data)


class _Pager(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 60


@api_view(["GET"])
@permission_classes([AllowAny])
def search(request):
    """GET /marketplace/search/?q=Toyota Premio 2015 Soroti&... (all filters in listings.filters)."""
    qs = apply_filters(_live(), request.query_params)
    pager = _Pager()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response(_cards(request, page))
    resp.data["search_words"] = search_words(request.query_params.get("q"))
    resp.data["sponsor"] = category_sponsor(request.query_params.get("category"), request)
    return resp


def category_sponsor(cat_value, request=None):
    """The business paying to sponsor this category (or its parent), if any."""
    if not cat_value:
        return None
    from apps.billing.models import Promotion
    v = str(cat_value)
    cat = (Category.objects.filter(pk=int(v)) if v.isdigit() else Category.objects.filter(slug=v)).first()
    now = timezone.now()
    while cat is not None:
        p = (Promotion.objects.filter(type__effect="category_sponsor", status="active", ends_at__gt=now, category=cat,
                                      business__is_active=True).select_related("business").first())
        if p and p.business.status == BusinessStatus.VERIFIED:
            b = p.business
            return {"business": {"id": b.id, "name": b.name, "slug": b.slug,
                                 "logo": request.build_absolute_uri(b.logo.url) if (b.logo and request) else None},
                    "category": cat.name, "until": p.ends_at}
        cat = cat.parent
    return None


@api_view(["GET"])
@permission_classes([AllowAny])
def categories(request):
    """Category tree with live advert counts."""
    return Response(_category_counts())


@api_view(["GET"])
@permission_classes([AllowAny])
def category_filters(request, slug):
    """The filters to show for one category, built from its details (Stage 3
    dynamic fields). Choice fields come with how many live adverts use each option."""
    cat = get_object_or_404(Category, slug=slug, is_active=True)
    cat_ids = descendant_ids(cat)
    out = []
    for f in fields_for_category(cat):
        if not f.is_filterable:
            continue
        item = {"key": f.key, "label": f.label, "type": f.field_type, "unit": f.unit, "help_text": f.help_text}
        if f.field_type == "multichoice":
            options = [o.strip() for o in (f.choices or "").splitlines() if o.strip()]
            item["param"] = f"attr_{f.key}"
            item["options"] = [{"value": o} for o in options]
        elif f.field_type == "location":
            item["param"] = f"attr_{f.key}"
            item["options_from"] = "/api/v1/locations/districts/"
        elif f.field_type == "choice":
            counts = dict(Listing.objects.live().filter(category_id__in=cat_ids, field_values__field=f)
                          .order_by().values_list("field_values__value").annotate(n=Count("id", distinct=True)))
            options = [o.strip() for o in (f.choices or "").splitlines() if o.strip()]
            item["param"] = f"attr_{f.key}"
            item["options"] = [{"value": o, "count": counts.get(o, 0)} for o in options]
        elif f.field_type in ("number", "decimal", "measurement"):
            item["params"] = [f"attr_{f.key}_min", f"attr_{f.key}_max"]
        elif f.field_type == "boolean":
            item["param"] = f"attr_{f.key}"
            item["options"] = [{"value": "true"}, {"value": "false"}]
        else:
            item["param"] = f"attr_{f.key}"
        out.append(item)
    general = [
        {"key": "price", "params": ["min_price", "max_price"]},
        {"key": "condition", "param": "condition", "options": [c for c, _ in Listing.CONDITIONS]},
        {"key": "listing_type", "param": "listing_type", "options": [c for c, _ in Listing.TYPES]},
        {"key": "posted", "param": "posted", "options": ["today", "7d", "30d"]},
        {"key": "seller_type", "param": "seller_type", "options": ["individual", "business", "dealer", "agent"]},
        {"key": "verified", "param": "verified", "options": ["true"]},
    ]
    return Response({"category": {"id": cat.id, "name": cat.name, "slug": cat.slug},
                     "general": general, "details": out,
                     "orderings": ["relevant", "newest", "oldest", "price_asc", "price_desc", "popular"]})
