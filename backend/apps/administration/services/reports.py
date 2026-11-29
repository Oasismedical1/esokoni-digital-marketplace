"""Exportable reports (CSV, Excel, printable HTML for PDF) - Stage 7.9."""
import csv
from datetime import timedelta
import io

from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import escape


def _users(start, end):
    from django.contrib.auth import get_user_model
    U = get_user_model()
    for u in U.objects.filter(date_joined__gte=start, date_joined__lt=end).order_by("date_joined"):
        yield {"id": u.id, "joined": timezone.localtime(u.date_joined).strftime("%Y-%m-%d"), "type": u.account_type,
               "active": u.is_active, "phone_verified": u.phone_verified}  # no names/emails: data minimisation


def _listings(start, end):
    from apps.listings.models import Listing
    for l in Listing.objects.filter(created_at__gte=start, created_at__lt=end).select_related("category", "district"):
        yield {"reference": l.public_reference, "created": timezone.localtime(l.created_at).strftime("%Y-%m-%d"),
               "category": l.category.name, "district": l.district.name if l.district else "", "status": l.status,
               "price": l.price, "views": l.views_count}


def _businesses(start, end):
    from apps.businesses.models import Business
    for b in Business.objects.filter(created_at__gte=start, created_at__lt=end).select_related("district"):
        yield {"id": b.id, "name": b.name, "type": b.business_type, "district": b.district.name if b.district else "",
               "status": b.status, "created": timezone.localtime(b.created_at).strftime("%Y-%m-%d")}


def _revenue(start, end):
    from apps.billing.models import Invoice
    for inv in Invoice.objects.filter(status="paid", paid_at__gte=start, paid_at__lt=end).order_by("paid_at"):
        yield {"invoice": inv.number, "paid": timezone.localtime(inv.paid_at).strftime("%Y-%m-%d"),
               "description": inv.description, "subtotal": inv.subtotal, "discount": inv.discount, "total": inv.total}


def _reconciliation(start, end):
    from .finance import reconciliation_rows
    yield from reconciliation_rows(start, end)


def _cases(start, end):
    from ..models import ComplaintCase
    from .complaints import hours_to_resolve
    for c in ComplaintCase.objects.filter(created_at__gte=start, created_at__lt=end):
        yield {"case": c.number, "type": c.case_type, "category": c.category, "priority": c.priority, "status": c.status,
               "opened": timezone.localtime(c.created_at).strftime("%Y-%m-%d"), "hours_to_resolve": hours_to_resolve(c)}


REPORTS = {  # name: (rows function, permission needed)
    "users": (_users, "analytics.export"),
    "listings": (_listings, "analytics.export"),
    "businesses": (_businesses, "analytics.export"),
    "revenue": (_revenue, "finance.view"),
    "reconciliation": (_reconciliation, "finance.view"),
    "cases": (_cases, "complaints.view"),
}


def render(name, rows, fmt, start, end):
    rows = list(rows)
    headers = list(rows[0].keys()) if rows else ["(no records)"]
    stamp = f"{start.date()}_to_{(end - timedelta(days=1)).date()}"
    filename = f"esokoni_{name}_{stamp}"
    if fmt == "xlsx":
        try:
            from openpyxl import Workbook
        except ImportError:
            return None
        wb = Workbook()
        ws = wb.active
        ws.title = name[:30]
        ws.append(headers)
        for r in rows:
            ws.append([str(v) if v is not None and not isinstance(v, (int, float)) else v for v in r.values()])
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return resp
    if fmt == "html":
        body = "".join("<tr>" + "".join(f"<td>{escape(str(v if v is not None else ''))}</td>" for v in r.values()) + "</tr>"
                       for r in rows)
        head = "".join(f"<th>{escape(h)}</th>" for h in headers)
        html = (f"<!doctype html><html><head><meta charset='utf-8'><title>{escape(filename)}</title>"
                "<style>body{font-family:Arial;font-size:12px}table{border-collapse:collapse;width:100%}"
                "td,th{border:1px solid #ccc;padding:4px;text-align:left}</style></head><body>"
                f"<h2>ESOKONI - {escape(name.title())} report</h2><p>{escape(stamp.replace('_', ' '))}. "
                f"Generated {timezone.localtime():%Y-%m-%d %H:%M}. Use your browser's Print &gt; Save as PDF.</p>"
                f"<table><tr>{head}</tr>{body}</table></body></html>")
        return HttpResponse(html)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    for r in rows:
        w.writerow(["" if v is None else v for v in r.values()])
    resp = HttpResponse(buf.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    return resp
