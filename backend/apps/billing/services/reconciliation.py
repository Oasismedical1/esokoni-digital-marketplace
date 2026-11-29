"""Payments: starting a Pesapal checkout, verifying the result with Pesapal,
switching services on exactly once, refunds/reversals, and daily expiry."""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.services import notify

from ..models import FinancialAuditLog, Invoice, PaymentAttempt, Promotion, Receipt, Refund, Subscription
from . import flutterwave, pesapal
from . import promotions as promo_svc
from .invoicing import audit
from .numbering import next_number
from .subscriptions import activate_subscription

log = logging.getLogger(__name__)


class PaymentError(Exception):
    pass


def _billing_address(user):
    phone = (user.phone_number or "").strip()
    addr = {"email_address": user.email, "country_code": "UG",
            "first_name": user.first_name or "", "last_name": user.last_name or ""}
    if phone:
        addr["phone_number"] = phone
    return addr


MANUAL = ("mtn_code", "airtel_code")


def _check_payable(invoice):
    if invoice.status != "unpaid":
        raise PaymentError(f"This invoice is {invoice.get_status_display().lower()}.")
    if invoice.total <= 0:
        raise PaymentError("Nothing to pay on this invoice.")


def _new_attempt(invoice, provider):
    n = invoice.attempts.count() + 1
    return PaymentAttempt.objects.create(invoice=invoice, provider=provider, merchant_reference=f"{invoice.number}-P{n}",
                                         amount=invoice.total, currency=invoice.currency)


def start_payment(invoice, callback_url, provider="pesapal"):
    """Pesapal or Flutterwave hosted checkout. Returns the attempt (with redirect_url)."""
    _check_payable(invoice)
    attempt = _new_attempt(invoice, provider)
    user = invoice.user
    try:
        if provider == "flutterwave":
            link = flutterwave.create_payment(
                tx_ref=attempt.merchant_reference, amount=invoice.total, currency=invoice.currency,
                description=invoice.description, redirect_url=callback_url,
                customer={"email": user.email, "phonenumber": user.phone_number or "",
                          "name": user.full_name or user.email})
            attempt.redirect_url = link
        else:
            resp = pesapal.submit_order(merchant_reference=attempt.merchant_reference, amount=invoice.total,
                                        currency=invoice.currency, description=invoice.description,
                                        callback_url=callback_url, billing=_billing_address(user))
            attempt.order_tracking_id = resp["order_tracking_id"]
            attempt.redirect_url = resp["redirect_url"]
    except (pesapal.PesapalError, flutterwave.FlutterwaveError) as exc:
        attempt.status = "failed"
        attempt.raw_status = {"error": str(exc)}
        attempt.save(update_fields=["status", "raw_status"])
        audit("payment_start_failed", invoice, user, f"{provider}: {exc}")
        raise PaymentError("Payment could not be started. Please try again in a moment or choose another method.")
    attempt.status = "pending"
    attempt.save(update_fields=["order_tracking_id", "redirect_url", "status"])
    audit("payment_started", invoice, user, f"{provider} {attempt.merchant_reference} {attempt.order_tracking_id or ''}")
    return attempt


def merchant_code_instructions(invoice, provider):
    codes = getattr(settings, "ESOKONI_MOMO_CODES", {}) or {}
    info = codes.get("mtn" if provider == "mtn_code" else "airtel") or {}
    if not info.get("code"):
        raise PaymentError("This payment method is not available.")
    return {
        "method": provider,
        "network": "MTN Mobile Money" if provider == "mtn_code" else "Airtel Money",
        "merchant_code": info["code"],
        "merchant_name": info.get("name", "ESOKONI"),
        "dial": info.get("ussd", ""),
        "amount": f"{invoice.total:.0f}",
        "currency": invoice.currency,
        "reference": invoice.number,
        "steps": [
            f"Dial {info.get('ussd') or 'your mobile money menu'} and choose to pay a merchant.",
            f"Enter merchant code {info['code']} ({info.get('name', 'ESOKONI')}).",
            f"Enter the amount UGX {invoice.total:,.0f} and confirm with your PIN.",
            "Copy the transaction ID from the confirmation SMS and submit it here with the phone number you paid from.",
        ],
        "note": "Your package or promotion starts as soon as ESOKONI confirms the payment (usually within working hours).",
    }


@transaction.atomic
def submit_merchant_code_payment(invoice, provider, transaction_id, phone, user):
    """Customer reports a merchant-code payment. Staff must confirm it before anything starts."""
    _check_payable(invoice)
    merchant_code_instructions(invoice, provider)  # method must be enabled
    tid = "".join(str(transaction_id or "").split())[:60]
    if len(tid) < 6:
        raise PaymentError("Enter the transaction ID from your mobile money SMS.")
    if PaymentAttempt.objects.filter(provider=provider, customer_reference__iexact=tid).exists():
        raise PaymentError("This transaction ID has already been submitted.")
    if invoice.attempts.filter(provider__in=MANUAL, status="submitted").exists():
        raise PaymentError("A payment for this invoice is already waiting for confirmation.")
    attempt = _new_attempt(invoice, provider)
    attempt.customer_reference = tid
    attempt.payer_phone = str(phone or "")[:30]
    attempt.payment_method = "MTN MoMo" if provider == "mtn_code" else "Airtel Money"
    attempt.status = "submitted"
    attempt.save()
    audit("merchant_code_submitted", invoice, user, f"{provider} txn {tid} from {attempt.payer_phone}")
    from django.contrib.auth import get_user_model
    for staff in get_user_model().objects.filter(is_staff=True, is_active=True)[:20]:
        notify(staff, "staff_alert", f"Mobile money payment to confirm - {invoice.number}",
               f"{attempt.payment_method} txn {tid}, UGX {invoice.total:,.0f}", f"/billing/admin/payments/{attempt.merchant_reference}")
    notify(user, "payment_pending", f"Payment details received - {invoice.number}",
           f"We are checking your {attempt.payment_method} payment (transaction {tid}). Your services start as soon "
           "as it is confirmed.", f"/billing/invoices/{invoice.number}", dedupe_key=f"pay-pending:{attempt.pk}")
    return attempt


@transaction.atomic
def confirm_merchant_code_payment(attempt_pk, staff, amount_received, note=""):
    attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_pk)
    invoice = Invoice.objects.select_for_update().get(pk=attempt.invoice_id)
    if attempt.provider not in MANUAL or attempt.status != "submitted":
        raise PaymentError("Only submitted merchant-code payments can be confirmed.")
    amount = _decimal(amount_received)
    if amount is None or amount < invoice.total:
        raise PaymentError(f"Amount received must be at least UGX {invoice.total:,.0f}.")
    attempt.paid_amount = amount
    attempt.status = "completed"
    attempt.completed_at = timezone.now()
    attempt.reviewed_by = staff
    attempt.reviewed_at = attempt.completed_at
    attempt.review_note = note[:255]
    attempt.confirmation_code = attempt.customer_reference
    attempt.save()
    audit("merchant_code_confirmed", invoice, staff, f"{attempt.provider} txn {attempt.customer_reference} UGX {amount:,.0f}")
    _mark_paid_and_fulfil(invoice, attempt)
    return attempt


@transaction.atomic
def reject_merchant_code_payment(attempt_pk, staff, reason):
    attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_pk)
    if attempt.provider not in MANUAL or attempt.status != "submitted":
        raise PaymentError("Only submitted merchant-code payments can be rejected.")
    if not (reason or "").strip():
        raise PaymentError("Give a reason so the customer knows what to do.")
    attempt.status = "failed"
    attempt.reviewed_by = staff
    attempt.reviewed_at = timezone.now()
    attempt.review_note = reason[:255]
    attempt.save()
    audit("merchant_code_rejected", attempt.invoice, staff, f"txn {attempt.customer_reference}: {reason}")
    notify(attempt.invoice.user, "payment_failed", f"Payment not confirmed - {attempt.invoice.number}",
           f"We could not confirm transaction {attempt.customer_reference}: {reason}",
           f"/billing/invoices/{attempt.invoice.number}")
    return attempt


def _decimal(v):
    try:
        return Decimal(str(v))
    except (InvalidOperation, TypeError, ValueError):
        return None


def verify(attempt):
    """Ask the provider for the real status and act on it. Safe to call many times."""
    if attempt.provider == "flutterwave":
        try:
            data = flutterwave.verify_by_reference(attempt.merchant_reference)
        except flutterwave.FlutterwaveError as exc:
            if "no transaction" in str(exc).lower():
                data = {"status": "pending"}
            else:
                raise
        return apply_outcome(attempt.pk, normalize_flutterwave(data))
    if attempt.provider in MANUAL or not attempt.order_tracking_id:
        return attempt  # merchant-code payments are confirmed by staff
    data = pesapal.get_status(attempt.order_tracking_id)
    return apply_status(attempt.pk, data)


def normalize_pesapal(data):
    try:
        code = int(data.get("status_code"))
    except (TypeError, ValueError):
        code = None
    desc = str(data.get("payment_status_description") or "").upper()
    if code == 1 and desc == "COMPLETED":
        outcome = "completed"
    elif code == 3 or desc == "REVERSED":
        outcome = "reversed"
    elif code == 2 or desc == "FAILED":
        outcome = "failed"
    else:
        outcome = "pending"
    return {"outcome": outcome, "amount": data.get("amount"), "currency": data.get("currency"),
            "reference": data.get("merchant_reference"), "method": data.get("payment_method"),
            "account": data.get("payment_account"), "confirmation": data.get("confirmation_code"), "raw": data}


def normalize_flutterwave(data):
    st = str(data.get("status") or "").lower()
    outcome = {"successful": "completed", "failed": "failed", "cancelled": "failed"}.get(st, "pending")
    customer = data.get("customer") or {}
    return {"outcome": outcome, "amount": data.get("amount"), "currency": data.get("currency"),
            "reference": data.get("tx_ref"), "method": data.get("payment_type"),
            "account": customer.get("phone_number") or "", "confirmation": data.get("flw_ref"), "raw": data}


def apply_status(attempt_pk, data):
    """Pesapal GetTransactionStatus result."""
    return apply_outcome(attempt_pk, normalize_pesapal(data))


@transaction.atomic
def apply_outcome(attempt_pk, norm):
    attempt = PaymentAttempt.objects.select_for_update().select_related("invoice").get(pk=attempt_pk)
    invoice = Invoice.objects.select_for_update().get(pk=attempt.invoice_id)
    attempt.raw_status = norm.get("raw") or {}
    attempt.last_checked_at = timezone.now()
    attempt.payment_method = str(norm.get("method") or attempt.payment_method or "")[:40]
    attempt.payment_account = str(norm.get("account") or "")[:60]
    attempt.confirmation_code = str(norm.get("confirmation") or "")[:80]
    paid = _decimal(norm.get("amount"))
    attempt.paid_amount = paid
    outcome = norm["outcome"]

    if outcome == "completed":
        problems = []
        if str(norm.get("reference") or attempt.merchant_reference) != attempt.merchant_reference:
            problems.append("reference mismatch")
        if str(norm.get("currency") or invoice.currency).upper() != invoice.currency:
            problems.append("currency mismatch")
        if paid is None or paid < invoice.total:
            problems.append(f"paid {paid} < due {invoice.total}")
        if problems:
            attempt.status = "invalid"
            attempt.save()
            audit("payment_mismatch", invoice, None, f"{attempt.provider}: " + "; ".join(problems))
            return attempt
        attempt.status = "completed"
        attempt.completed_at = attempt.completed_at or timezone.now()
        attempt.save()
        _mark_paid_and_fulfil(invoice, attempt)
    elif outcome == "reversed":
        attempt.status = "reversed"
        attempt.save()
        if invoice.status == "paid":
            _undo(invoice, attempt, kind="reversal", amount=paid or invoice.total,
                  reason="Payment reversed by the payment provider", actor=None)
    elif outcome == "failed":
        attempt.status = "failed"
        attempt.save()
        audit("payment_failed", invoice, None, f"{attempt.provider} {attempt.merchant_reference}")
    else:
        # not paid yet (or unknown): keep waiting, never switch anything on
        attempt.status = "pending"
        attempt.save()
    return attempt


def _mark_paid_and_fulfil(invoice, attempt):
    if invoice.status == "paid" and invoice.fulfilled_at:
        audit("payment_duplicate_ignored", invoice, None, attempt.merchant_reference)
        return  # already done: never give the same service twice
    if invoice.status not in ("unpaid", "paid"):
        audit("payment_on_closed_invoice", invoice, None, f"{invoice.status}: {attempt.merchant_reference}")
        return
    now = timezone.now()
    invoice.status = "paid"
    invoice.paid_at = invoice.paid_at or now
    invoice.save(update_fields=["status", "paid_at"])
    receipt = Receipt.objects.filter(invoice=invoice).first() or Receipt.objects.create(
        number=next_number("receipt", "RCP"), invoice=invoice, attempt=attempt, amount=attempt.paid_amount or invoice.total,
        currency=invoice.currency, payment_method=attempt.payment_method)
    fulfil(invoice, now)
    audit("payment_completed", invoice, None, f"{attempt.merchant_reference} {attempt.payment_method} receipt {receipt.number}")
    notify(invoice.user, "payment_confirmed", f"Payment received - {invoice.number}",
           f"Thank you. Receipt {receipt.number} for UGX {invoice.total:,.0f}.", f"/billing/invoices/{invoice.number}")


def fulfil(invoice, now=None):
    """Switch on everything the invoice paid for. Runs once per invoice."""
    if invoice.fulfilled_at:
        return
    now = now or timezone.now()
    for item in invoice.items.select_related("subscription__plan", "promotion__type"):
        if item.subscription_id and item.subscription.status == "pending":
            activate_subscription(item.subscription, now)
        if item.promotion_id and item.promotion.status == "pending":
            promo_svc.activate(item.promotion, now)
    invoice.fulfilled_at = now
    invoice.save(update_fields=["fulfilled_at"])


def _undo(invoice, attempt, *, kind, amount, reason, actor):
    """Refund or reversal: record it and switch the services off."""
    Refund.objects.create(invoice=invoice, attempt=attempt, kind=kind, amount=amount, reason=reason,
                          ended_services=True, recorded_by=actor)
    for item in invoice.items.select_related("subscription", "promotion"):
        if item.subscription_id and item.subscription.status == "active":
            s = item.subscription
            s.status = "ended"
            s.ends_at = timezone.now()
            s.note = reason[:255]
            s.save(update_fields=["status", "ends_at", "note"])
        if item.promotion_id and item.promotion.status in ("active", "pending"):
            promo_svc.end(item.promotion)
    invoice.status = "reversed" if kind == "reversal" else "refunded"
    invoice.save(update_fields=["status"])
    audit(kind, invoice, actor, f"UGX {amount:,.0f}: {reason}")
    notify(invoice.user, "payment_reversed" if kind == "reversal" else "refund",
           f"Invoice {invoice.number} {invoice.get_status_display().lower()}",
           f"{reason}. The services on this invoice have been switched off.", f"/billing/invoices/{invoice.number}")


@transaction.atomic
def record_refund(invoice, amount, reason, actor, end_services=True):
    """Staff record a refund they made (through the Pesapal dashboard)."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status != "paid":
        raise PaymentError("Only paid invoices can be refunded.")
    if end_services:
        _undo(invoice, None, kind="refund", amount=amount, reason=reason, actor=actor)
    else:
        Refund.objects.create(invoice=invoice, kind="refund", amount=amount, reason=reason, recorded_by=actor)
        audit("partial_refund", invoice, actor, f"UGX {amount:,.0f}: {reason} (services kept)")
    return invoice


def cancel_invoice(invoice, actor=None, reason="Cancelled"):
    if invoice.status != "unpaid":
        raise PaymentError("Only unpaid invoices can be cancelled.")
    invoice.status = "cancelled"
    invoice.save(update_fields=["status"])
    for item in invoice.items.select_related("subscription", "promotion"):
        if item.subscription_id and item.subscription.status == "pending":
            item.subscription.status = "cancelled"
            item.subscription.save(update_fields=["status"])
        if item.promotion_id and item.promotion.status == "pending":
            item.promotion.status = "cancelled"
            item.promotion.save(update_fields=["status"])
    audit("invoice_cancelled", invoice, actor, reason)


# ---------------- daily jobs ----------------

def expire_subscriptions(now=None):
    now = now or timezone.now()
    n = 0
    for sub in Subscription.objects.filter(status="active", ends_at__lte=now).select_related("plan", "business", "user"):
        sub.status = "expired"
        sub.save(update_fields=["status"])
        who = sub.business.name if sub.business_id else "Your account"
        notify(sub.user, "subscription_expired", f"{sub.plan.name} package expired",
               f"{who} is back on the free package. Existing adverts stay up until they expire; renew to post more.",
               "/billing/plans")
        n += 1
    return n


def send_renewal_reminders(now=None):
    now = now or timezone.now()
    days_list = sorted(getattr(settings, "ESOKONI_RENEWAL_REMINDER_DAYS", [7, 3, 1]), reverse=True)
    sent = 0
    for sub in Subscription.objects.filter(status="active", ends_at__gt=now).select_related("plan", "business", "user"):
        left = (sub.ends_at - now).total_seconds() / 86400
        for d in days_list:
            if left <= d and d not in (sub.reminder_days_sent or []):
                who = f"{sub.business.name}'s" if sub.business_id else "Your"
                notify(sub.user, "subscription_renewal", f"{who} {sub.plan.name} package ends in {max(1, int(left + 0.999))} day(s)",
                       "Renew now to keep your package benefits. Renewal is manual: choose Renew and pay with Pesapal.",
                       "/billing/subscription")
                sub.reminder_days_sent = sorted(set((sub.reminder_days_sent or []) + [x for x in days_list if x >= d]))
                sub.save(update_fields=["reminder_days_sent"])
                sent += 1
                break
    return sent


def cancel_stale_invoices(now=None):
    now = now or timezone.now()
    n = 0
    for inv in Invoice.objects.filter(status="unpaid", due_at__lt=now):
        if inv.attempts.filter(status__in=["pending", "submitted"]).exists():
            continue  # a payment may still be completing; reconcile first
        cancel_invoice(inv, None, "Not paid by the due date")
        n += 1
    return n


def reconcile_pending(max_age_days=3):
    """Re-check payments still marked pending with Pesapal (in case an IPN was missed)."""
    since = timezone.now() - timedelta(days=max_age_days)
    checked = 0
    qs = (PaymentAttempt.objects.filter(status__in=["pending", "initiated"], created_at__gte=since)
          .filter(Q(provider="pesapal", order_tracking_id__isnull=False) | Q(provider="flutterwave")))
    for a in qs:
        try:
            verify(a)
            checked += 1
        except (pesapal.PesapalError, flutterwave.FlutterwaveError) as exc:
            log.warning("Reconcile %s failed: %s", a.merchant_reference, exc)
    return checked
