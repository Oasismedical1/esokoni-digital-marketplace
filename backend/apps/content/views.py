"""Public content + SEO endpoints (Stage 9 needs these) and staff content management.

Public:
  GET content/banners/?placement=home_hero[&category=<slug>]
  GET pages/                      footer/information pages
  GET pages/<slug>/
  GET seo/meta/?path=/listings/ESK-ABC123   title, description, Open Graph, JSON-LD for any page
  GET seo/sitemap.xml             GET seo/robots.txt
  GET share/listings/<ref>/       GET share/businesses/<slug>/   link previews for WhatsApp/Facebook/X
Staff (permission content.manage):
  admin/content/banners/  admin/content/banners/<id>/  admin/content/pages/  admin/content/pages/<id>/
"""
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.html import escape
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.administration.permissions import AdminPermission
from apps.administration.services import audit

from . import seo
from .models import Banner, Page
from .serializers import BannerAdminSerializer, BannerSerializer, PageListSerializer, PageSerializer

CanManage = AdminPermission.require("content.manage")
SITEMAP_LIMIT = 45000


def banners_for(placement, request=None, category=None, limit=8):
    qs = Banner.objects.showing().filter(placement=placement)
    if placement == "category_top":
        qs = qs.filter(category=category) if category is not None else qs.none()
    return BannerSerializer(qs[:limit], many=True, context={"request": request}).data


@api_view(["GET"])
@permission_classes([AllowAny])
def banners(request):
    placement = request.query_params.get("placement", "home_hero")
    category = None
    if request.query_params.get("category"):
        from apps.categories.models import Category
        category = Category.objects.filter(slug=request.query_params["category"]).first()
    return Response(banners_for(placement, request, category))


@api_view(["GET"])
@permission_classes([AllowAny])
def pages(request):
    return Response(PageListSerializer(Page.objects.filter(is_published=True), many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def page_detail(request, slug):
    p = get_object_or_404(Page, slug=slug, is_published=True)
    return Response({**PageSerializer(p).data, "meta": seo.page_meta(p)})


def _meta_for_path(path, request):
    from apps.businesses.models import Business, BusinessStatus
    from apps.categories.models import Category
    from apps.listings.models import Listing
    parts = [p for p in str(path or "/").split("?")[0].split("/") if p]
    if not parts:
        return seo.home_meta()
    kind, key = parts[0], parts[1] if len(parts) > 1 else ""
    if kind == "listings" and key:
        l = Listing.objects.live().select_related("category", "district").filter(public_reference__iexact=key).first()
        if l:
            return seo.listing_meta(l, request)
    elif kind == "businesses" and key:
        b = Business.objects.filter(slug=key, is_active=True, status=BusinessStatus.VERIFIED).select_related(
            "district").first()
        if b:
            return seo.business_meta(b, request)
    elif kind == "categories" and key:
        c = Category.objects.filter(slug=key, is_active=True).first()
        if c:
            return seo.category_meta(c)
    elif kind == "pages" and key:
        p = Page.objects.filter(slug=key, is_published=True).first()
        if p:
            return seo.page_meta(p)
    return None


@api_view(["GET"])
@permission_classes([AllowAny])
def seo_meta(request):
    meta = _meta_for_path(request.query_params.get("path", "/"), request)
    if meta is None:
        return Response({"detail": "Nothing public at this address.", "robots": "noindex"}, status=404)
    return Response(meta)


def sitemap(request):
    from apps.businesses.models import Business, BusinessStatus
    from apps.categories.models import Category
    from apps.listings.models import Listing
    from apps.communications.services.template_service import site_url
    base = site_url()
    rows = [(base + "/", None, "daily", "1.0")]
    rows += [(f"{base}/categories/{c.slug}", None, "daily", "0.8")
             for c in Category.objects.filter(is_active=True, is_prohibited=False).only("slug")]
    rows += [(f"{base}/pages/{p.slug}", p.updated_at, "monthly", "0.4") for p in Page.objects.filter(is_published=True)]
    rows += [(f"{base}/businesses/{b.slug}", b.updated_at, "weekly", "0.6")
             for b in Business.objects.filter(is_active=True, status=BusinessStatus.VERIFIED).only("slug", "updated_at")]
    rows += [(f"{base}/listings/{ref}", updated, "weekly", "0.7")
             for ref, updated in Listing.objects.live().order_by("-published_at")
             .values_list("public_reference", "updated_at")[:SITEMAP_LIMIT]]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, mod, freq, prio in rows:
        out.append(f"<url><loc>{escape(loc)}</loc>" + (f"<lastmod>{mod:%Y-%m-%d}</lastmod>" if mod else "") +
                   f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>")
    out.append("</urlset>")
    return HttpResponse("\n".join(out), content_type="application/xml")


def robots(request):
    from apps.communications.services.template_service import site_url
    body = "\n".join(["User-agent: *", "Disallow: /account", "Disallow: /admin", "Disallow: /my/",
                      "Disallow: /messages", "Disallow: /api/", "Allow: /",
                      f"Sitemap: {request.build_absolute_uri('/api/v1/seo/sitemap.xml')}",
                      f"# Website: {site_url()}", ""])
    return HttpResponse(body, content_type="text/plain")


def share_listing(request, ref):
    meta = _meta_for_path(f"/listings/{ref}", request)
    if meta is None:
        raise Http404
    return HttpResponse(seo.share_html(meta))


def share_business(request, slug):
    meta = _meta_for_path(f"/businesses/{slug}", request)
    if meta is None:
        raise Http404
    return HttpResponse(seo.share_html(meta))


# ---------------- staff ----------------

@api_view(["GET", "POST"])
@permission_classes([CanManage])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def admin_banners(request):
    if request.method == "POST":
        ser = BannerAdminSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        b = ser.save(created_by=request.user)
        audit.record(request, "content.banner_created", ("banner", b.pk, b.title))
        return Response(BannerAdminSerializer(b, context={"request": request}).data, status=201)
    qs = Banner.objects.all()
    if request.query_params.get("placement"):
        qs = qs.filter(placement=request.query_params["placement"])
    return Response(BannerAdminSerializer(qs, many=True, context={"request": request}).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([CanManage])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def admin_banner_detail(request, pk):
    b = get_object_or_404(Banner, pk=pk)
    if request.method == "DELETE":
        audit.record(request, "content.banner_deleted", ("banner", b.pk, b.title))
        for f in (b.image, b.mobile_image):
            if f:
                f.delete(save=False)
        b.delete()
        return Response(status=204)
    ser = BannerAdminSerializer(b, data=request.data, partial=True, context={"request": request})
    ser.is_valid(raise_exception=True)
    ser.save()
    audit.record(request, "content.banner_changed", ("banner", b.pk, b.title))
    return Response(ser.data)


@api_view(["GET", "POST"])
@permission_classes([CanManage])
def admin_pages(request):
    if request.method == "POST":
        ser = PageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p = ser.save(updated_by=request.user)
        audit.record(request, "content.page_created", ("page", p.pk, p.slug))
        return Response(ser.data, status=201)
    return Response(PageSerializer(Page.objects.all(), many=True).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([CanManage])
def admin_page_detail(request, pk):
    p = get_object_or_404(Page, pk=pk)
    before = PageSerializer(p).data
    if request.method == "DELETE":
        audit.record(request, "content.page_deleted", ("page", p.pk, p.slug), before=before)
        p.delete()
        return Response(status=204)
    ser = PageSerializer(p, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save(updated_by=request.user)
    audit.record(request, "content.page_changed", ("page", p.pk, p.slug), before=before, after=ser.data)
    return Response(ser.data)
