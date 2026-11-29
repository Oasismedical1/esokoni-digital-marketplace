"""Creating invoices for packages and promotions."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..models import FinancialAuditLog, Invoice, InvoiceItem, Promotion, Subscription
from .numbering import next_number
from .subscriptions import current_plan


def audit(action, invoice=None, actor=None, detail=""):
    FinancialAuditLog.objects.create(action=action, invoice=invoice, actor=actor, detail=detail)


def _new_invoice(user, business, description):
    days = getattr(settings, "ESOKONI_INVOICE_DUE_DAYS", 7)
    return Invoice.objects.create(number=next_number("invoice", "INV"), user=user, business=business,
                                  description=description[:100], due_at=timezone.now() + timedelta(days=days))


@transaction.atomic
def invoice_subscription(user, business, plan):
    sub = Subscription.objects.create(user=user, business=business, plan=plan, status="pending")
    who = business.name if business else user.full_name or user.email
    inv = _new_invoice(user, business, f"ESOKONI {plan.name} package - {who}")
    InvoiceItem.objects.create(invoice=inv, kind="subscription", subscription=sub, unit_price=plan.price,
                               amount=plan.price, description=f"{plan.name} package, {plan.period_days} days")
    inv.subtotal = inv.total = plan.price
    inv.save(update_fields=["subtotal", "total"])
    audit("invoice_created", inv, user, f"Subscription {plan.code} UGX {plan.price:,.0f}")
    _announce(inv)
    return inv, sub


@transaction.atomic
def invoice_promotion(user, promo):
    """Promotions get the discount of the buyer's current package (for that account)."""
    t = promo.type
    subject_business = promo.business if promo.business_id else (promo.listing.business if promo.listing_id else None)
    plan = current_plan(user, subject_business)
    pct = plan.promotion_discount_percent if plan else 0
    discount = (t.price * Decimal(pct) / Decimal(100)).quantize(Decimal("1"))
    target = (f"advert {promo.listing.public_reference}" if promo.listing_id else
              promo.business.name if promo.business_id else "")
    inv = _new_invoice(user, promo.business, f"ESOKONI {t.name} - {target}")
    InvoiceItem.objects.create(invoice=inv, kind="promotion", promotion=promo, unit_price=t.price, amount=t.price,
                               description=f"{t.name}, {t.duration_days} days ({target})")
    inv.subtotal = t.price
    inv.discount = discount
    inv.total = t.price - discount
    inv.save(update_fields=["subtotal", "discount", "total"])
    audit("invoice_created", inv, user, f"Promotion {t.code} UGX {inv.total:,.0f}" + (f" ({pct}% off)" if pct else ""))
    _announce(inv)
    return inv


def _announce(inv):
    """Invoice record by e-mail and in the notification centre (no SMS/push: the user is paying right now)."""
    if not inv.total:
        return
    from apps.notifications.services import notify
    notify(inv.user, "invoice_issued", f"Invoice {inv.number}: UGX {inv.total:,.0f}",
           f"{inv.description}. Due by {timezone.localtime(inv.due_at):%d %b %Y}." if inv.due_at else inv.description,
           f"/billing/invoices/{inv.number}", channels=["email"], dedupe_key=f"invoice:{inv.number}")
