"""Search and filtering for public listings. Shared by the listings API, the
marketplace search, saved-search alerts and recommendations, so they always
agree on what 'matches' means.

Query parameters:
  q              words to find in title, description, reference, location, category,
                 seller name, business name and category details (brand, model, year...)
  category       category slug or id (includes sub-categories)
  listing_type   sale | rent | lease | hire | service | opportunity
  condition      new | like_new | used_good | used_fair | refurbished
  district, town, locality   id or slug
  min_price, max_price
  price_type     fixed | negotiable | on_request | free | contact
  negotiable     true | false
  posted         today | 7d | 30d
  seller_type    individual | business | dealer | agent
  verified       true  (verified businesses or phone-verified sellers)
  featured       true
  business       business id or slug
  seller         seller user id
  attr_<key>     exact value of a category detail, e.g. attr_make=Toyota
  attr_<key>_min / attr_<key>_max   range for number details, e.g. attr_year_min=2012
  ordering       relevant | newest | oldest | price_asc | price_desc | popular
"""
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db.models import Case, DecimalField, Exists, IntegerField, OuterRef, Q, Value, When
from django.db.models.functions import Cast
from django.utils import timezone

from apps.categories.models import Category, CategoryFieldValue
from apps.categories.serializers import descendant_ids

TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}

ORDERINGS = {
    "newest": ("-is_featured", "-is_boosted", "-published_at", "-id"),
    "oldest": ("published_at", "id"),
    "price_asc": ("price", "-published_at"),
    "price_desc": ("-price", "-published_at"),
    "popular": ("-views_count", "-published_at"),
    "relevant": ("-is_boosted", "-relevance", "-rank", "-is_featured", "-published_at", "-id"),
}

FILTER_KEYS = {"q", "category", "listing_type", "condition", "district", "town", "locality",
               "min_price", "max_price", "price_type", "negotiable", "posted", "seller_type", "verified",
               "featured", "business", "seller", "ordering"}

# words that only add noise to a search ("land for sale in Soroti")
STOPWORDS = {"a", "an", "the", "for", "in", "at", "on", "of", "and", "or", "with", "to", "near", "sale",
             "selling", "buy", "cheap", "good", "best", "is", "are", "my", "i", "want", "need", "looking"}
NUMERIC = r"^-?[0-9]+(\.[0-9]+)?$"
DEC = DecimalField(max_digits=20, decimal_places=4)


def _id_or_slug(qs, field, value):
    value = str(value).strip()
    if not value:
        return qs
    if value.isdigit():
        return qs.filter(**{f"{field}_id": int(value)})
    return qs.filter(**{f"{field}__slug": value})


def _decimal(value):
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None


def search_words(q):
    """Split a search into useful words. Simple plurals are trimmed so that
    'cows' finds 'cow' and 'houses' finds 'house'."""
    words = []
    for raw in re.findall(r"[\w\-]+", (q or "").lower())[:10]:
        if raw in STOPWORDS or len(raw) < 2:
            continue
        # trim plurals on plain words only: never on references or codes such as ESK-6QT25S or 4x4s
        if (len(raw) > 3 and raw.endswith("s") and not raw.endswith("ss") and raw.isalpha()):
            raw = raw[:-1]
        words.append(raw)
    return words


def clean_params(params):
    """Keep only recognised search keys (used when saving a search)."""
    out = {}
    for k, v in params.items():
        if v in (None, ""):
            continue
        if k in FILTER_KEYS or k.startswith("attr_"):
            out[k] = str(v)[:120]
    return out


def _word_q(word):
    attr_match = CategoryFieldValue.objects.filter(listing=OuterRef("pk"), value__icontains=word,
                                                   field__is_searchable=True)
    return (Q(title__icontains=word) | Q(description__icontains=word) | Q(public_reference__iexact=word) |
            Q(location_text__icontains=word) | Q(town__name__icontains=word) | Q(district__name__icontains=word) |
            Q(locality__name__icontains=word) | Q(category__name__icontains=word) |
            Q(business__name__icontains=word) | Q(seller__first_name__iexact=word) |
            Exists(attr_match))


def _attr_range(qs, key, lo=None, hi=None):
    # only cast values that really are numbers, so a stray text value can't break the query
    num = Case(When(value__regex=NUMERIC, then=Cast("value", DEC)), default=None, output_field=DEC)
    vals = CategoryFieldValue.objects.filter(listing=OuterRef("pk"), field__key=key).annotate(num=num)
    if lo is not None:
        vals = vals.filter(num__gte=lo)
    if hi is not None:
        vals = vals.filter(num__lte=hi)
    return qs.filter(Exists(vals))


def apply_filters(qs, params):
    words = search_words(params.get("q"))
    for word in words:
        qs = qs.filter(_word_q(word))

    cat = str(params.get("category") or "").strip()
    if cat:
        category = Category.objects.filter(id=int(cat)).first() if cat.isdigit() else Category.objects.filter(slug=cat).first()
        qs = qs.filter(category_id__in=descendant_ids(category)) if category else qs.none()

    for key in ("listing_type", "condition", "price_type"):
        val = str(params.get(key) or "").strip()
        if val:
            qs = qs.filter(**{key: val})

    for key in ("district", "town", "locality", "business"):
        if params.get(key):
            qs = _id_or_slug(qs, key, params.get(key))

    seller = str(params.get("seller") or "").strip()
    if seller.isdigit():
        qs = qs.filter(seller_id=int(seller))

    lo = _decimal(params.get("min_price")) if params.get("min_price") else None
    hi = _decimal(params.get("max_price")) if params.get("max_price") else None
    if lo is not None:
        qs = qs.filter(price__gte=lo)
    if hi is not None:
        qs = qs.filter(price__lte=hi)

    neg = str(params.get("negotiable") or "").lower()
    if neg in TRUE:
        qs = qs.filter(negotiable=True)
    elif neg in FALSE:
        qs = qs.filter(negotiable=False)

    posted = str(params.get("posted") or "").lower()
    days = {"today": 1, "24h": 1, "7d": 7, "week": 7, "30d": 30, "month": 30}.get(posted)
    if days:
        qs = qs.filter(published_at__gte=timezone.now() - timedelta(days=days))

    stype = str(params.get("seller_type") or "").lower()
    if stype == "individual":
        qs = qs.filter(business__isnull=True, advertiser_role="owner")
    elif stype == "business":
        qs = qs.filter(business__isnull=False)
    elif stype in ("dealer", "agent"):
        qs = qs.filter(advertiser_role=stype)

    if str(params.get("verified") or "").lower() in TRUE:
        from apps.administration.models import SellerVerification
        now = timezone.now()
        person_ok = Exists(SellerVerification.objects.filter(user=OuterRef("seller"), status="verified")
                           .filter(Q(verified_until__isnull=True) | Q(verified_until__gt=now)))
        qs = qs.filter(Q(business__status="verified") | (Q(business__isnull=True) & person_ok))

    if str(params.get("featured") or "").lower() in TRUE:
        qs = qs.filter(is_featured=True)

    for key, value in params.items():
        if not key.startswith("attr_") or not str(value).strip():
            continue
        name = key[5:]
        if name.endswith("_min") or name.endswith("_max"):
            num = _decimal(value)
            if num is not None:
                qs = _attr_range(qs, name[:-4], lo=num if name.endswith("_min") else None,
                                 hi=num if name.endswith("_max") else None)
            continue
        v = str(value).strip()
        # 'several choices' details are stored as A|B|C, so also match one item in the list
        one = (Q(value__iexact=v) | Q(value__istartswith=v + "|") | Q(value__iendswith="|" + v) |
               Q(value__icontains="|" + v + "|"))
        qs = qs.filter(Exists(CategoryFieldValue.objects.filter(listing=OuterRef("pk"), field__key=name).filter(one)))

    choice = str(params.get("ordering") or ("relevant" if words else "newest")).strip()
    if choice == "relevant" and not words:
        choice = "newest"
    if choice == "relevant":
        phrase = " ".join(words)
        qs = qs.annotate(relevance=Case(
            When(title__icontains=phrase, then=Value(3)),
            When(Q(*[Q(title__icontains=w) for w in words]), then=Value(2)),
            default=Value(1), output_field=IntegerField()))
        # PostgreSQL full-text ranking breaks ties (title counts more than description)
        from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
        vector = SearchVector("title", weight="A", config="simple") + SearchVector("description", weight="B", config="simple")
        qs = qs.annotate(rank=SearchRank(vector, SearchQuery(" ".join(words), search_type="plain", config="simple")))
    return qs.order_by(*ORDERINGS.get(choice, ORDERINGS["newest"])).distinct()
