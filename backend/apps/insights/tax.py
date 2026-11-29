"""VAT and tax details shown on invoices and receipts. ESOKONI prices are VAT-inclusive.
Until ESOKONI is VAT-registered, ESOKONI_VAT_RATE stays 0 and no VAT is shown.
When URA registers ESOKONI, set ESOKONI_VAT_RATE=18 and ESOKONI_TIN in .env - no code change."""
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings


def vat_rate():
    return Decimal(str(getattr(settings, "ESOKONI_VAT_RATE", 0) or 0))


def info():
    rate = vat_rate()
    return {
        "company": getattr(settings, "ESOKONI_LEGAL_NAME", "ESOKONI"),
        "tin": getattr(settings, "ESOKONI_TIN", ""),
        "vat_registered": rate > 0,
        "vat_rate": float(rate),
        "prices_include_vat": True,
        "note": (f"Prices include VAT at {rate.normalize()}%." if rate > 0 else "ESOKONI is not VAT-registered; no VAT is charged."),
    }


def vat_in(total):
    """The VAT part of a VAT-inclusive amount (0 when not registered)."""
    rate = vat_rate()
    if rate <= 0 or not total:
        return Decimal("0")
    total = Decimal(str(total))
    return (total * rate / (Decimal(100) + rate)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def receipt_line(amount):
    """One line of HTML for the printable receipt."""
    from html import escape
    i = info()
    parts = [escape(i["company"])]
    if i["tin"]:
        parts.append(f"TIN {escape(i['tin'])}")
    if i["vat_registered"]:
        parts.append(f"VAT included ({i['vat_rate']:g}%): UGX {vat_in(amount):,.0f}")
    else:
        parts.append("No VAT charged (not VAT-registered)")
    return '<p class="muted">' + " · ".join(parts) + "</p>"
