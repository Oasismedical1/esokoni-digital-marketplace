from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.html import escape
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.security.permissions import IsAdminUser  # staff + two-factor (Stage 8B)
from rest_framework.response import Response

from apps.businesses.models import Business
from apps.businesses.permissions import can_manage_business
from apps.categories.models import Category
from apps.listings.models import Listing

from .models import (CreditEntry, FinancialAuditLog, Invoice, IPNLog, PaymentAttempt, Plan, Promotion,
                     PromotionType, Refund, Subscription, subject_q)
from .serializers import (CreditEntrySerializer, InvoiceSerializer, PlanSerializer, PromotionSerializer,
                          PromotionTypeSerializer, SubscriptionSerializer)
from .services import flutterwave, pesapal


def _tax_line(amount):
    """Stage 8C: TIN and VAT line on receipts (no VAT until ESOKONI_VAT_RATE is set)."""
    try:
        from apps.insights.tax import receipt_line
        return receipt_line(amount)
    except Exception:
        return ""


def _perm(code):
    from apps.administration.permissions import AdminPermission
    return AdminPermission.require(code)


def _audit(request, action, target, reason="", after=None):
    from apps.administration.services import audit
    audit.record(request, action, target, after=after or {}, reason=reason)
from .services import promotions as promo_svc
from .services import reconciliation as pay
from .services.invoicing import audit, invoice_promotion, invoice_subscription
from .services.subscriptions import (active_listing_count, active_subscription, credit_balance, current_plan,
                                     free_plan)


def _business_for(request, value, *, must_manage=True):
    """Resolve ?business= (id or slug). Only owners/admins may buy for a business."""
    if value in (None, "", "null"):
        return None
    v = str(value)
    b = get_object_or_404(Business, pk=int(v)) if v.isdigit() else get_object_or_404(Business, slug=v)
    from apps.administration.permissions import has_admin_perm
    if must_manage and not (b.owner_id == request.user.id or can_manage_business(b, request.user)
                            or has_admin_perm(request.user, "finance.manage")):
        from rest_framework.exceptions import PermissionDenied
        raise PermissionDenied("Only the owner or a business admin can manage this business's billing.")
    return b


def _my_invoices(user):
    from apps.businesses.models import BusinessMembership, MembershipRole, MembershipStatus
    biz = BusinessMembership.objects.filter(user=user, status=MembershipStatus.ACTIVE,
                                            role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).values("business_id")
    return Invoice.objects.filter(Q(user=user) | Q(business_id__in=biz) | Q(business__owner=user))


# ---------------- catalogue ----------------

@api_view(["GET"])
@permission_classes([AllowAny])
def plans(request):
    qs = Plan.objects.filter(is_active=True, is_public=True)
    return Response(PlanSerializer(qs, many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def promotion_types(request):
    qs = PromotionType.objects.filter(is_active=True)
    target = request.query_params.get("target")
    if target:
        qs = qs.filter(target=target)
    return Response(PromotionTypeSerializer(qs, many=True).data)


# ---------------- my package ----------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_subscription(request):
    """?business=<id or slug> for a business account; otherwise the personal account."""
    business = _business_for(request, request.query_params.get("business"))
    user = business.owner if business else request.user
    sub = active_subscription(user, business)
    plan = current_plan(user, business)
    used = active_listing_count(user, business)
    limit = plan.max_active_listings if plan else None
    pending = Subscription.objects.filter(subject_q(user, business), status="pending").order_by("-created_at").first()
    return Response({
        "account": {"business": business.id if business else None, "name": business.name if business else request.user.full_name},
        "plan": PlanSerializer(plan).data if plan else None,
        "subscription": SubscriptionSerializer(sub).data if sub else None,
        "on_free_plan": sub is None,
        "active_listings": used,
        "listing_limit": limit,
        "listings_left": None if limit is None else max(0, limit - used),
        "featured_credits": credit_balance(user, business),
        "pending_invoice": pending.invoice_items.first().invoice.number if pending and pending.invoice_items.exists() else None,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def subscribe(request):
    """POST {plan: code, business?: id}. Free plan: switched straight back to free.
    Paid plan: returns a UGX invoice to pay. Same plan again = renewal."""
    business = _business_for(request, request.data.get("business"))
    plan = get_object_or_404(Plan, code=request.data.get("plan"), is_active=True)
    from apps.administration.permissions import has_admin_perm
    if not plan.is_public and not has_admin_perm(request.user, "finance.manage"):
        return Response({"detail": "This package is arranged with ESOKONI staff. Please contact us."}, status=400)
    if not plan.allowed_for(business):
        msg = "This package is for businesses." if plan.subject == "business" else "This package is for personal accounts."
        return Response({"plan": [msg]}, status=400)
    owner = business.owner if business else request.user
    if plan.is_free or plan.price <= 0:
        sub = active_subscription(owner, business)
        if sub:
            return Response({"detail": f"You are on {sub.plan.name} until {timezone.localtime(sub.ends_at):%d %b %Y}. "
                                       "It returns to the free package automatically when it ends."}, status=400)
        return Response({"detail": "You are on the free package.", "plan": PlanSerializer(plan).data})
    # one unpaid invoice per account at a time: cancel older unpaid package invoices
    for old in Invoice.objects.filter(subject_q(owner, business), status="unpaid", items__kind="subscription").distinct():
        pay.cancel_invoice(old, request.user, "Replaced by a new package choice")
    inv, _sub = invoice_subscription(owner if business else request.user, business, plan)
    return Response(InvoiceSerializer(inv).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def credits(request):
    business = _business_for(request, request.query_params.get("business"))
    user = business.owner if business else request.user
    rows = CreditEntry.objects.filter(subject_q(user, business))[:100]
    return Response({"balance": credit_balance(user, business), "history": CreditEntrySerializer(rows, many=True).data})


# ---------------- promotions ----------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def my_promotions(request):
    """GET my promotions. POST {type, listing?: reference, business?: id, category?: id or slug, use_credit?: true}"""
    if request.method == "GET":
        from apps.listings.views import managed_business_ids
        qs = Promotion.objects.filter(Q(buyer=request.user) | Q(business_id__in=managed_business_ids(request.user)) |
                                      Q(listing__business_id__in=managed_business_ids(request.user))).distinct()
        qs = qs.select_related("type", "listing", "business", "category")[:200]
        return Response(PromotionSerializer(qs, many=True).data)

    ptype = get_object_or_404(PromotionType, code=request.data.get("type"))
    listing = business = category = None
    if ptype.target == "listing":
        listing = get_object_or_404(Listing, public_reference=str(request.data.get("listing") or ""))
    else:
        business = _business_for(request, request.data.get("business"))
        if business is None:
            return Response({"business": ["Choose the business to promote."]}, status=400)
    cat = request.data.get("category")
    if cat:
        cat = str(cat)
        category = (Category.objects.filter(pk=int(cat)) if cat.isdigit() else Category.objects.filter(slug=cat)).first()
    try:
        category = promo_svc.check_eligibility(request.user, ptype, listing=listing, business=business, category=category)
    except promo_svc.PromotionError as exc:
        return Response({"detail": str(exc)}, status=400)
    promo = Promotion.objects.create(type=ptype, buyer=request.user, listing=listing, business=business,
                                     category=category if ptype.effect in ("category_highlight", "category_sponsor") else None)
    use_credit = str(request.data.get("use_credit", "")).lower() in ("1", "true", "yes")
    if use_credit:
        try:
            promo_svc.pay_with_credit(request.user, promo)
        except promo_svc.PromotionError as exc:
            promo.status = "cancelled"
            promo.save(update_fields=["status"])
            return Response({"detail": str(exc)}, status=400)
        return Response({"promotion": PromotionSerializer(promo).data, "invoice": None}, status=201)
    if ptype.price <= 0:
        promo_svc.activate(promo)
        return Response({"promotion": PromotionSerializer(promo).data, "invoice": None}, status=201)
    inv = invoice_promotion(request.user, promo)
    return Response({"promotion": PromotionSerializer(promo).data, "invoice": InvoiceSerializer(inv).data}, status=201)


# ---------------- invoices & payment ----------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def invoices(request):
    qs = _my_invoices(request.user).prefetch_related("items").distinct()
    st = request.query_params.get("status")
    if st:
        qs = qs.filter(status=st)
    return Response(InvoiceSerializer(qs[:100], many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def invoice_detail(request, number):
    inv = get_object_or_404(_my_invoices(request.user).distinct(), number=number)
    return Response(InvoiceSerializer(inv).data)


def _callback_url(request, provider="pesapal"):
    if provider == "flutterwave":
        url = getattr(settings, "FLUTTERWAVE_REDIRECT_URL", "")
        return url or request.build_absolute_uri("/api/v1/billing/flutterwave/callback/")
    url = getattr(settings, "PESAPAL_CALLBACK_URL", "")
    return url or request.build_absolute_uri("/api/v1/billing/pesapal/callback/")


def enabled_methods():
    codes = getattr(settings, "ESOKONI_MOMO_CODES", {}) or {}
    out = []
    if pesapal.is_configured() and getattr(settings, "PESAPAL_IPN_ID", ""):
        out.append({"method": "pesapal", "name": "Pesapal", "kind": "online",
                    "covers": "MTN Mobile Money, Airtel Money, Visa and Mastercard", "instant": True})
    if flutterwave.is_configured():
        out.append({"method": "flutterwave", "name": "Flutterwave", "kind": "online",
                    "covers": "Mobile money (Uganda) and cards", "instant": True})
    if (codes.get("mtn") or {}).get("code"):
        out.append({"method": "mtn_code", "name": "MTN MoMo merchant code", "kind": "merchant_code",
                    "merchant_code": codes["mtn"]["code"], "instant": False})
    if (codes.get("airtel") or {}).get("code"):
        out.append({"method": "airtel_code", "name": "Airtel Money merchant code", "kind": "merchant_code",
                    "merchant_code": codes["airtel"]["code"], "instant": False})
    return out


@api_view(["GET"])
@permission_classes([AllowAny])
def payment_methods(request):
    """The ways a seller can pay right now (only those that are set up)."""
    return Response(enabled_methods())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def pay_invoice(request, number):
    """{method: pesapal | flutterwave | mtn_code | airtel_code} (default pesapal).
    Online methods return redirect_url (send the user there). Merchant codes return the
    code and steps; then the customer submits the transaction ID to .../submit-transaction/."""
    inv = get_object_or_404(_my_invoices(request.user).distinct(), number=number)
    method = str(request.data.get("method") or "pesapal")
    if method not in [m["method"] for m in enabled_methods()]:
        return Response({"method": ["This payment method is not available."]}, status=400)
    try:
        if method in pay.MANUAL:
            pay._check_payable(inv)
            return Response(pay.merchant_code_instructions(inv, method))
        attempt = pay.start_payment(inv, _callback_url(request, method), provider=method)
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"method": method, "redirect_url": attempt.redirect_url, "reference": attempt.merchant_reference,
                     "order_tracking_id": attempt.order_tracking_id}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_transaction(request, number):
    """After paying to an MTN/Airtel merchant code: {method, transaction_id, phone}."""
    inv = get_object_or_404(_my_invoices(request.user).distinct(), number=number)
    method = str(request.data.get("method") or "")
    if method not in pay.MANUAL:
        return Response({"method": ["Use mtn_code or airtel_code."]}, status=400)
    try:
        attempt = pay.submit_merchant_code_payment(inv, method, request.data.get("transaction_id"),
                                                   request.data.get("phone") or request.user.phone_number, request.user)
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"status": attempt.status, "reference": attempt.merchant_reference,
                     "detail": "Thank you. ESOKONI will confirm your payment shortly; you will get a notification."},
                    status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_invoice(request, number):
    inv = get_object_or_404(_my_invoices(request.user).distinct(), number=number)
    try:
        pay.cancel_invoice(inv, request.user, "Cancelled by customer")
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response(InvoiceSerializer(inv).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def check_payment(request, number):
    """'I have paid' button: asks Pesapal again (never trusts the browser)."""
    inv = get_object_or_404(_my_invoices(request.user).distinct(), number=number)
    attempt = (inv.attempts.filter(Q(provider="pesapal", order_tracking_id__isnull=False) | Q(provider="flutterwave"))
               .exclude(status="failed").order_by("-created_at").first())
    if not attempt:
        submitted = inv.attempts.filter(status="submitted").exists()
        return Response({"detail": "Your mobile money payment is waiting for ESOKONI to confirm it." if submitted
                         else "No online payment has been started for this invoice."}, status=400)
    try:
        pay.verify(attempt)
    except (pesapal.PesapalError, flutterwave.FlutterwaveError):
        return Response({"detail": "Could not reach Pesapal. Please try again shortly."}, status=503)
    inv.refresh_from_db()
    return Response(InvoiceSerializer(inv).data)


def _verify_by_tracking(tracking_id, reference):
    attempt = PaymentAttempt.objects.filter(order_tracking_id=tracking_id).first()
    if not attempt and reference:
        attempt = PaymentAttempt.objects.filter(merchant_reference=reference).first()
        if attempt and not attempt.order_tracking_id:
            attempt.order_tracking_id = tracking_id
            attempt.save(update_fields=["order_tracking_id"])
    if not attempt:
        return None, "unknown payment"
    try:
        pay.verify(attempt)
    except pesapal.PesapalError as exc:
        return attempt, f"status check failed: {exc}"
    attempt.refresh_from_db()
    return attempt, attempt.status


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def pesapal_ipn(request):
    """Pesapal server-to-server notification. We never trust its contents: we look the
    payment up with GetTransactionStatus before doing anything."""
    src = request.data if request.method == "POST" else request.query_params
    tracking = str(src.get("OrderTrackingId") or src.get("orderTrackingId") or "")
    reference = str(src.get("OrderMerchantReference") or src.get("orderMerchantReference") or "")
    ntype = str(src.get("OrderNotificationType") or src.get("orderNotificationType") or "")
    log_row = IPNLog.objects.create(order_tracking_id=tracking[:64], merchant_reference=reference[:50],
                                    notification_type=ntype[:30], payload=dict(src.items()) if hasattr(src, "items") else {})
    ok = 200
    if tracking:
        _attempt, result = _verify_by_tracking(tracking, reference)
        if result.startswith("status check failed") or result == "unknown payment":
            ok = 500
    else:
        result, ok = "no tracking id", 500
    log_row.result = result[:255]
    log_row.save(update_fields=["result"])
    return Response({"orderNotificationType": ntype or "IPNCHANGE", "orderTrackingId": tracking,
                     "orderMerchantReference": reference, "status": ok})


@api_view(["GET"])
@permission_classes([AllowAny])
def pesapal_callback(request):
    """Where Pesapal sends the customer back. Checks the payment, then (if the website
    address is set) redirects to the website's payment-result page."""
    tracking = request.query_params.get("OrderTrackingId", "")
    reference = request.query_params.get("OrderMerchantReference", "")
    attempt, result = _verify_by_tracking(tracking, reference) if tracking else (None, "missing")
    number = attempt.invoice.number if attempt else ""
    site = getattr(settings, "ESOKONI_SITE_URL", "").rstrip("/")
    if site:
        return HttpResponseRedirect(f"{site}/billing/result?invoice={number}&status={result}")
    return Response({"invoice": number, "status": result})


@api_view(["POST"])
@permission_classes([AllowAny])
def flutterwave_webhook(request):
    """Flutterwave server notification. Accepted only with the right 'verif-hash'
    header, and even then the payment is re-checked with Flutterwave's verify API."""
    if not flutterwave.webhook_is_genuine(request.headers.get("verif-hash")):
        IPNLog.objects.create(provider="flutterwave", result="rejected: bad verif-hash",
                              payload={"event": str(request.data.get("event", ""))[:50]})
        return Response({"detail": "invalid signature"}, status=401)
    data = request.data.get("data") or {}
    ref = str(data.get("tx_ref") or "")
    row = IPNLog.objects.create(provider="flutterwave", merchant_reference=ref[:50],
                                order_tracking_id=str(data.get("id") or "")[:64],
                                notification_type=str(request.data.get("event") or "")[:30],
                                payload=request.data if isinstance(request.data, dict) else {})
    attempt = PaymentAttempt.objects.filter(provider="flutterwave", merchant_reference=ref).first()
    if not attempt:
        row.result = "unknown payment"
    else:
        try:
            pay.verify(attempt)
            attempt.refresh_from_db()
            row.result = attempt.status
        except flutterwave.FlutterwaveError as exc:
            row.result = f"verify failed: {exc}"[:255]
    row.save(update_fields=["result"])
    return Response({"received": True})


@api_view(["GET"])
@permission_classes([AllowAny])
def flutterwave_callback(request):
    """Where Flutterwave sends the customer back (?status=&tx_ref=&transaction_id=).
    The query string is not trusted: the payment is verified with Flutterwave."""
    ref = request.query_params.get("tx_ref", "")
    attempt = PaymentAttempt.objects.filter(provider="flutterwave", merchant_reference=ref).first()
    result = "unknown payment"
    if attempt:
        try:
            pay.verify(attempt)
            attempt.refresh_from_db()
            result = attempt.status
        except flutterwave.FlutterwaveError:
            result = "pending"
    number = attempt.invoice.number if attempt else ""
    site = getattr(settings, "ESOKONI_SITE_URL", "").rstrip("/")
    if site:
        return HttpResponseRedirect(f"{site}/billing/result?invoice={number}&status={result}")
    return Response({"invoice": number, "status": result})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def receipt_print(request, number):
    """Printable receipt (HTML)."""
    inv = get_object_or_404(_my_invoices(request.user).distinct(), receipt__number=number)
    r = inv.receipt
    who = inv.business.name if inv.business_id else (inv.user.full_name or inv.user.email)
    rows = "".join(f"<tr><td>{escape(i.description)}</td><td style='text-align:right'>{i.amount:,.0f}</td></tr>"
                   for i in inv.items.all())
    disc = f"<tr><td>Discount</td><td style='text-align:right'>-{inv.discount:,.0f}</td></tr>" if inv.discount else ""
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Receipt {escape(r.number)}</title>
<style>body{{font-family:Arial,sans-serif;max-width:640px;margin:24px auto;color:#222}}table{{width:100%;border-collapse:collapse}}
td,th{{padding:6px;border-bottom:1px solid #ddd}}h1{{margin:0}}.muted{{color:#666}}</style></head><body>
<h1>ESOKONI</h1><p class="muted">Payment receipt</p>
<p><b>Receipt:</b> {escape(r.number)}<br><b>Invoice:</b> {escape(inv.number)}<br>
<b>Date:</b> {timezone.localtime(r.issued_at):%d %b %Y %H:%M}<br><b>Received from:</b> {escape(who)}<br>
<b>Paid by:</b> {escape(r.payment_method or 'Pesapal')}</p>
<table><tr><th style='text-align:left'>Item</th><th style='text-align:right'>UGX</th></tr>{rows}{disc}
<tr><th style='text-align:left'>Total paid</th><th style='text-align:right'>{r.amount:,.0f}</th></tr></table>
{_tax_line(r.amount)}
<p class="muted">Payments are for ESOKONI advertising services only. ESOKONI does not take payment for goods sold by advertisers.</p>
<script>window.print && setTimeout(function(){{window.print()}},300)</script></body></html>"""
    return HttpResponse(html)


# ---------------- staff: financial dashboard ----------------

@api_view(["GET"])
@permission_classes([_perm("finance.view")])
def admin_summary(request):
    """?days=30 (default). Revenue and activity for the finance dashboard."""
    try:
        days = max(1, min(366, int(request.query_params.get("days", 30))))
    except ValueError:
        days = 30
    since = timezone.now() - timedelta(days=days)
    paid = Invoice.objects.filter(status="paid", paid_at__gte=since)
    by_plan = list(Subscription.objects.filter(invoice_items__invoice__in=paid).values("plan__name")
                   .annotate(revenue=Sum("invoice_items__invoice__total"), count=Count("id")).order_by("-revenue"))
    by_promo = list(Promotion.objects.filter(invoice_items__invoice__in=paid).values("type__name")
                    .annotate(revenue=Sum("invoice_items__invoice__total"), count=Count("id")).order_by("-revenue"))
    now = timezone.now()
    return Response({
        "period_days": days,
        "revenue": paid.aggregate(s=Sum("total"))["s"] or 0,
        "paid_invoices": paid.count(),
        "unpaid_invoices": Invoice.objects.filter(status="unpaid").count(),
        "unpaid_amount": Invoice.objects.filter(status="unpaid").aggregate(s=Sum("total"))["s"] or 0,
        "refunds": Refund.objects.filter(created_at__gte=since).aggregate(s=Sum("amount"))["s"] or 0,
        "failed_payments": PaymentAttempt.objects.filter(status="failed", created_at__gte=since).count(),
        "payments_needing_review": PaymentAttempt.objects.filter(status="invalid").count(),
        "revenue_by_plan": by_plan,
        "revenue_by_promotion": by_promo,
        "active_subscriptions": list(Subscription.objects.filter(status="active", ends_at__gt=now)
                                     .values("plan__name").annotate(count=Count("id")).order_by("-count")),
        "active_promotions": Promotion.objects.filter(status="active", ends_at__gt=now).count(),
        "pesapal": {"environment": getattr(settings, "PESAPAL_ENV", "sandbox"), "configured": pesapal.is_configured(),
                    "ipn_registered": bool(getattr(settings, "PESAPAL_IPN_ID", ""))},
        "flutterwave": {"configured": flutterwave.is_configured(),
                        "webhook_hash_set": bool(getattr(settings, "FLUTTERWAVE_SECRET_HASH", ""))},
        "payment_methods": [m["method"] for m in enabled_methods()],
        "revenue_by_method": list(PaymentAttempt.objects.filter(status="completed", invoice__in=paid)
                                  .values("provider").annotate(revenue=Sum("paid_amount"), count=Count("id"))
                                  .order_by("-revenue")),
        "merchant_code_payments_waiting": PaymentAttempt.objects.filter(status="submitted").count(),
    })


@api_view(["POST"])
@permission_classes([_perm("finance.manage")])
def admin_refund(request, number):
    """Record a refund made through the Pesapal dashboard. {amount, reason, end_services: true}"""
    inv = get_object_or_404(Invoice, number=number)
    reason = str(request.data.get("reason") or "").strip()
    if not reason:
        return Response({"reason": ["Give a reason."]}, status=400)
    from decimal import Decimal, InvalidOperation
    try:
        amount = Decimal(str(request.data.get("amount") or inv.total))
    except InvalidOperation:
        return Response({"amount": ["Enter an amount."]}, status=400)
    if amount <= 0 or amount > inv.total:
        return Response({"amount": ["Amount must be more than 0 and not more than the invoice total."]}, status=400)
    end = str(request.data.get("end_services", "true")).lower() not in ("0", "false", "no")
    try:
        pay.record_refund(inv, amount, reason, request.user, end_services=end)
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    _audit(request, "finance.refund", ("invoice", inv.number, inv.description), reason,
           {"amount": str(amount), "end_services": end})
    inv.refresh_from_db()
    return Response(InvoiceSerializer(inv).data)


@api_view(["POST"])
@permission_classes([_perm("finance.manage")])
def admin_grant(request):
    """Staff switch on a package without online payment (enterprise deals, bank transfer,
    goodwill). {plan, user?: id, business?: id, note}. Always audit-logged."""
    from django.contrib.auth import get_user_model
    plan = get_object_or_404(Plan, code=request.data.get("plan"))
    business = _business_for(request, request.data.get("business"), must_manage=False)
    user = business.owner if business else get_object_or_404(get_user_model(), pk=request.data.get("user"))
    note = str(request.data.get("note") or "").strip()
    if not note:
        return Response({"note": ["Say why (e.g. 'Enterprise contract #12, paid by bank')."]}, status=400)
    if not plan.allowed_for(business):
        return Response({"plan": ["This package does not fit this account."]}, status=400)
    from .services.subscriptions import activate_subscription
    sub = Subscription.objects.create(user=user, business=business, plan=plan, status="pending", note=note[:255])
    activate_subscription(sub)
    _audit(request, "finance.manual_grant", ("subscription", sub.pk, str(sub)), note, {"plan": plan.code})
    audit("manual_grant", None, request.user, f"{plan.code} for {'business ' + business.name if business else user.email}: {note}")
    return Response(SubscriptionSerializer(sub).data, status=201)


# ---------------- staff: merchant-code payments ----------------

@api_view(["GET"])
@permission_classes([_perm("finance.view")])
def admin_pending_merchant_payments(request):
    """MTN/Airtel merchant-code payments waiting for a staff member to check the
    merchant statement and confirm."""
    rows = PaymentAttempt.objects.filter(status="submitted").select_related("invoice", "invoice__user").order_by("created_at")
    return Response([{
        "reference": a.merchant_reference, "invoice": a.invoice.number, "method": a.get_provider_display(),
        "transaction_id": a.customer_reference, "payer_phone": a.payer_phone, "amount_due": a.invoice.total,
        "customer": a.invoice.user.email, "submitted_at": a.created_at} for a in rows])


@api_view(["POST"])
@permission_classes([_perm("finance.manage")])
def admin_confirm_merchant_payment(request, reference):
    """{amount_received, note?} - only after checking the money is in the merchant account."""
    a = get_object_or_404(PaymentAttempt, merchant_reference=reference)
    try:
        pay.confirm_merchant_code_payment(a.pk, request.user, request.data.get("amount_received"),
                                          str(request.data.get("note") or ""))
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    _audit(request, "finance.merchant_payment_confirmed", ("paymentattempt", a.merchant_reference, a.customer_reference),
           str(request.data.get("note") or ""), {"amount_received": str(request.data.get("amount_received"))})
    a.invoice.refresh_from_db()
    return Response(InvoiceSerializer(a.invoice).data)


@api_view(["POST"])
@permission_classes([_perm("finance.manage")])
def admin_reject_merchant_payment(request, reference):
    """{reason} - e.g. 'No such transaction on our MTN statement'."""
    a = get_object_or_404(PaymentAttempt, merchant_reference=reference)
    try:
        pay.reject_merchant_code_payment(a.pk, request.user, str(request.data.get("reason") or ""))
    except pay.PaymentError as exc:
        return Response({"detail": str(exc)}, status=400)
    _audit(request, "finance.merchant_payment_rejected", ("paymentattempt", a.merchant_reference, a.customer_reference),
           str(request.data.get("reason") or ""))
    return Response({"status": "failed"})
