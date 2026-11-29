"""Search engine and link-preview data for the website (Stage 9 needs it from day one).

Website addresses used (keep the Stage 9 routes the same):
  /                        home
  /listings/<reference>    advert           /businesses/<slug>   business storefront
  /categories/<slug>       category         /sellers/<public id> seller profile
  /pages/<slug>            information page
"""
import json

from django.utils.html import escape, strip_tags

from apps.communications.services.template_service import site_url

SITE_NAME = "ESOKONI"
DEFAULT_DESCRIPTION = ("Buy and sell land, vehicles, phones, livestock, property and more across Uganda. "
                       "ESOKONI - Building connections. Creating opportunities.")


def _short(text, n=160):
    text = " ".join(strip_tags(str(text or "")).split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _abs_media(request, field):
    if not field:
        return ""
    try:
        url = field.url
    except ValueError:
        return ""
    return request.build_absolute_uri(url) if request is not None else url


def listing_meta(listing, request=None):
    from apps.listings.serializers import _primary_photo
    photo = _primary_photo(listing)
    image = _abs_media(request, photo.image) if photo else ""
    where = listing.district.name if listing.district_id else ""
    url = f"{site_url()}/listings/{listing.public_reference}"
    price = listing.price_label  # a property
    title = f"{listing.title} - {price}" + (f" in {where}" if where else "")
    ld = {"@context": "https://schema.org", "@type": "Product", "name": listing.title,
          "description": _short(listing.description, 300), "sku": listing.public_reference, "url": url,
          "category": listing.category.name if listing.category_id else ""}
    if image:
        ld["image"] = [image]
    if listing.price is not None and listing.price_type not in ("on_request", "contact"):
        ld["offers"] = {"@type": "Offer", "price": f"{listing.price:.0f}", "priceCurrency": listing.currency,
                        "availability": "https://schema.org/InStock" if listing.status == "published"
                        else "https://schema.org/SoldOut", "url": url,
                        "itemCondition": "https://schema.org/NewCondition" if listing.condition == "new"
                        else "https://schema.org/UsedCondition"}
    return _pack(title, _short(listing.description) or DEFAULT_DESCRIPTION, url, image, "product", ld)


def business_meta(b, request=None):
    url = f"{site_url()}/businesses/{b.slug}"
    image = _abs_media(request, b.logo) or _abs_media(request, b.banner)
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": b.name, "url": url,
          "description": _short(b.description, 300)}
    if b.district_id:
        ld["address"] = {"@type": "PostalAddress", "addressLocality": b.district.name, "addressCountry": "UG"}
    if image:
        ld["image"] = image
    return _pack(f"{b.name} on ESOKONI", _short(b.description) or f"{b.name} - adverts and contacts on ESOKONI.",
                 url, image, "profile", ld)


def category_meta(c, count=None):
    url = f"{site_url()}/categories/{c.slug}"
    desc = f"{c.name} for sale and rent across Uganda on ESOKONI." + (f" {count} adverts." if count else "")
    return _pack(f"{c.name} in Uganda - ESOKONI", desc, url, "", "website", None)


def page_meta(p):
    return _pack(f"{p.title} - ESOKONI", p.summary or _short(p.body), f"{site_url()}/pages/{p.slug}", "", "article", None)


def home_meta():
    ld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": site_url() + "/",
          "potentialAction": {"@type": "SearchAction", "target": site_url() + "/search?q={search_term_string}",
                              "query-input": "required name=search_term_string"}}
    return _pack("ESOKONI - Uganda's marketplace", DEFAULT_DESCRIPTION, site_url() + "/", "", "website", ld)


def _pack(title, description, url, image, og_type, ld):
    return {"title": title[:70], "description": description[:200], "canonical": url, "image": image,
            "og": {"og:title": title[:90], "og:description": description[:200], "og:url": url, "og:type": og_type,
                   "og:site_name": SITE_NAME, **({"og:image": image} if image else {})},
            "twitter": {"twitter:card": "summary_large_image" if image else "summary"},
            "json_ld": ld}


def share_html(meta):
    """Tiny page for WhatsApp/Facebook/X link previews; people are sent on to the website."""
    tags = "\n".join(f'<meta property="{escape(k)}" content="{escape(v)}">' for k, v in meta["og"].items())
    tags += "\n" + "\n".join(f'<meta name="{escape(k)}" content="{escape(v)}">' for k, v in meta["twitter"].items())
    ld = ""
    if meta["json_ld"]:
        data = json.dumps(meta["json_ld"]).replace("</", "<\\/")
        ld = '<script type="application/ld+json">' + data + "</script>"
    url = escape(meta["canonical"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{escape(meta['title'])}</title>
<meta name="description" content="{escape(meta['description'])}">
<link rel="canonical" href="{url}">
{tags}
{ld}
<meta http-equiv="refresh" content="0; url={url}">
</head><body><p><a href="{url}">Open on ESOKONI</a></p></body></html>"""
