"""Stage 8C endpoints (mounted at /api/v1/):

  POST insights/events/                      {"events": [{"type": "impression", "ref": "ESK-..."}, ...]}
        types: impression, whatsapp, call, share (views and "Show phone" are counted by Django itself),
               banner_impression / banner_click with "banner": <id>
  GET  insights/listings/<ref>/?days=30      one advert's numbers (seller or business staff)
  GET  insights/summary/?days=30&business=   all my adverts: totals and the best performers
  GET  insights/billing-info/                VAT / TIN details for invoices and receipts
  POST advertise/                            "Advertise with us" request (anyone)
  GET  admin/advertising-enquiries/          staff list;  PATCH admin/advertising-enquiries/<id>/
  POST billing/admin/custom-invoice/         staff: invoice for a banner or custom deal, paid by checkout
  GET  admin/insights/banners/<id>/?month=   banner impressions and clicks for the advertiser report
  GET  admin/kpis/?month=YYYY-MM             management KPIs
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from . import kpis as kpi_svc
from . import tax
from .models import METRICS, AdvertisingEnquiry, BannerDailyStat, ListingDailyStat
from .services import bump_banner, bump_many, listing_report, today, totals

EVENT_METRIC = {"impression": "impressions", "whatsapp": "whatsapp_clicks", "call": "call_clicks", "share": "shares"}


def _perm(code):
    from apps.administration.permissions import AdminPermission
    return AdminPermission.require(code)


class EventAnonThrottle(AnonRateThrottle):
    rate = "120/min"


class EventUserThrottle(UserRateThrottle):
    rate = "240/min"


class EnquiryThrottle(AnonRateThrottle):
    rate = "5/hour"


def _my_listings(user):
    from apps.listings.models import Listing
    from apps.listings.views import managed_business_ids
    return Listing.objects.filter(Q(seller=user) | Q(business_id__in=managed_business_ids(user)))


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([EventAnonThrottle, EventUserThrottle])
def events(request):
    from apps.listings.models import Listing
    raw = request.data.get("events") if hasattr(request.data, "get") else None
    if not isinstance(raw, list):
        return Response({"detail": "Send {\"events\": [...]}"}, status=400)
    raw = raw[:100]
    refs = {str(e.get("ref"))[:24] for e in raw if isinstance(e, dict) and e.get("ref")}
    me = request.user.id if request.user.is_authenticated else None
    ids = {r: (i, s) for r, i, s in Listing.objects.filter(public_reference__in=refs, status="published")
           .values_list("public_reference", "id", "seller_id")}
    grouped, counted = {}, 0
    for e in raw:
        if not isinstance(e, dict):
            continue
        kind = str(e.get("type") or "")
        if kind in ("banner_impression", "banner_click"):
            try:
                bump_banner(int(e.get("banner")), "impressions" if kind == "banner_impression" else "clicks")
                counted += 1
            except (TypeError, ValueError):
                pass
            continue
        metric = EVENT_METRIC.get(kind)
        hit = ids.get(str(e.get("ref")))
        if not metric or not hit or hit[1] == me:  # the seller looking at their own advert does not count
            continue
        grouped.setdefault(metric, []).append(hit[0])
        counted += 1
    for metric, listing_ids in grouped.items():
        bump_many(listing_ids, metric)
    return Response({"counted": counted})


def _days(request, default=30):
    try:
        return max(1, min(365, int(request.query_params.get("days", default))))
    except (TypeError, ValueError):
        return default


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def listing_insights(request, ref):
    listing = get_object_or_404(_my_listings(request.user), public_reference=ref)
    return Response(listing_report(listing, _days(request)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def summary(request):
    days = _days(request)
    qs = _my_listings(request.user)
    business = request.query_params.get("business")
    if business and str(business).isdigit():
        qs = qs.filter(business_id=int(business))
    start = today() - timedelta(days=days - 1)
    stats = ListingDailyStat.objects.filter(listing__in=qs, day__gte=start)
    per = (stats.values("listing_id").annotate(**{m: Sum(m) for m in METRICS}).order_by())
    titles = {i: (r, t, s) for i, r, t, s in qs.values_list("id", "public_reference", "title", "status")}
    rows = []
    for p in per:
        ref, title, status = titles.get(p["listing_id"], ("", "", ""))
        contacts = p["contact_reveals"] + p["whatsapp_clicks"] + p["call_clicks"] + p["inquiries"]
        rows.append({"reference": ref, "title": title, "status": status, "impressions": p["impressions"],
                     "views": p["views"], "contacts": contacts, "saves": p["saves"]})
    rows.sort(key=lambda r: (r["contacts"], r["views"]), reverse=True)
    return Response({"days": days, "totals": totals(stats), "adverts": rows[:20]})


@api_view(["GET"])
@permission_classes([AllowAny])
def billing_info(request):
    return Response(tax.info())


class EnquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = AdvertisingEnquiry
        fields = ["id", "company", "contact_name", "phone", "email", "placement", "months", "message", "status",
                  "staff_note", "invoice_number", "created_at"]
        read_only_fields = ["id", "status", "staff_note", "invoice_number", "created_at"]

    def validate_months(self, v):
        if not 1 <= v <= 24:
            raise serializers.ValidationError("Choose between 1 and 24 months.")
        return v


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([EnquiryThrottle])
def advertise(request):
    ser = EnquirySerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    enq = ser.save(user=request.user if request.user.is_authenticated else None)
    to = getattr(settings, "ESOKONI_SALES_EMAIL", "")
    if to:
        try:
            from django.core.mail import send_mail
            send_mail(f"Advertising request: {enq.company}",
                      f"{enq.contact_name} ({enq.phone} {enq.email})\n{enq.get_placement_display()}, {enq.months} month(s)\n\n{enq.message}",
                      None, [to], fail_silently=True)
        except Exception:
            pass
    return Response({"id": enq.id, "detail": "Thank you. The ESOKONI advertising team will call you within one working day."}, status=201)


@api_view(["GET"])
@permission_classes([_perm("finance.view")])
def admin_enquiries(request):
    qs = AdvertisingEnquiry.objects.all()
    st = request.query_params.get("status")
    if st:
        qs = qs.filter(status=st)
    return Response(EnquirySerializer(qs[:200], many=True).data)


@api_view(["PATCH"])
@permission_classes([_perm("finance.manage")])
def admin_enquiry_detail(request, pk):
    enq = get_object_or_404(AdvertisingEnquiry, pk=pk)
    for field in ("status", "staff_note"):
        if field in request.data:
            value = str(request.data[field])
            if field == "status" and value not in dict(AdvertisingEnquiry.STATUSES):
                return Response({"status": ["Unknown status."]}, status=400)
            setattr(enq, field, value)
    enq.save()
    return Response(EnquirySerializer(enq).data)


@api_view(["POST"])
@permission_classes([_perm("finance.manage")])
def custom_invoice(request):
    """{email or business, description, amount, enquiry?} -> an invoice the customer pays at checkout."""
    from apps.billing.models import InvoiceItem
    from apps.billing.serializers import InvoiceSerializer
    from apps.billing.services.invoicing import _announce, _new_invoice, audit
    from apps.businesses.models import Business
    description = str(request.data.get("description") or "").strip()
    try:
        amount = Decimal(str(request.data.get("amount") or "0").replace(",", ""))
    except InvalidOperation:
        amount = Decimal("0")
    if not description:
        return Response({"description": ["Say what the invoice is for, e.g. 'Homepage banner, January 2027'."]}, status=400)
    if amount <= 0:
        return Response({"amount": ["Enter the amount in shillings."]}, status=400)
    business = None
    b = request.data.get("business")
    if b:
        b = str(b)
        business = get_object_or_404(Business, pk=int(b)) if b.isdigit() else get_object_or_404(Business, slug=b)
        user = business.owner
    else:
        user = get_user_model().objects.filter(email__iexact=str(request.data.get("email") or "").strip()).first()
        if user is None:
            return Response({"email": ["No ESOKONI account uses this e-mail. Ask the advertiser to register first."]}, status=400)
    inv = _new_invoice(user, business, f"ESOKONI advertising - {description}")
    InvoiceItem.objects.create(invoice=inv, kind="advertising", unit_price=amount, amount=amount, description=description[:200])
    inv.subtotal = inv.total = amount
    inv.save(update_fields=["subtotal", "total"])
    audit("invoice_created", inv, request.user, f"Custom advertising invoice UGX {amount:,.0f}: {description}")
    _announce(inv)
    enq_id = request.data.get("enquiry")
    if enq_id and str(enq_id).isdigit():
        AdvertisingEnquiry.objects.filter(pk=int(enq_id)).update(status="quoted", invoice_number=inv.number)
    return Response(InvoiceSerializer(inv).data, status=201)


@api_view(["GET"])
@permission_classes([_perm("analytics.view")])
def banner_report(request, pk):
    from apps.content.models import Banner
    banner = get_object_or_404(Banner, pk=pk)
    y, m = kpi_svc.parse_month(request.query_params.get("month"))
    d_start, d_end, _, _ = kpi_svc.month_bounds(y, m)
    rows = BannerDailyStat.objects.filter(banner=banner, day__gte=d_start, day__lt=d_end).order_by("day")
    imp = sum(r.impressions for r in rows)
    clicks = sum(r.clicks for r in rows)
    return Response({"banner": {"id": banner.id, "title": banner.title, "link": banner.link}, "month": f"{y}-{m:02d}",
                     "impressions": imp, "clicks": clicks, "click_rate": round(100 * clicks / imp, 2) if imp else None,
                     "daily": [{"day": r.day.isoformat(), "impressions": r.impressions, "clicks": r.clicks} for r in rows]})


@api_view(["GET"])
@permission_classes([_perm("analytics.view")])
def admin_kpis(request):
    y, m = kpi_svc.parse_month(request.query_params.get("month"))
    return Response(kpi_svc.month_kpis(y, m))
