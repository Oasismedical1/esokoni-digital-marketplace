from django.utils import timezone

from apps.billing.services.numbering import next_number
from apps.notifications.services import notify

from ..models import ComplaintCase, ComplaintMessage

DISPUTE_NOTE = ("ESOKONI does not handle payment for goods between buyers and sellers, so it cannot guarantee "
                "those deals or refund them. We will review the conduct of the people and adverts involved and "
                "may restrict accounts that break our rules.")
HIGH_CATEGORIES = {"fraud", "stolen", "harassment"}


class CaseError(Exception):
    pass


def open_case(*, case_type, category, subject, description, complainant=None, contact_email="",
              listing=None, business=None, against_user=None, report=None):
    priority = "high" if category in HIGH_CATEGORIES else ("normal" if case_type != "support" else "low")
    case = ComplaintCase.objects.create(
        number=next_number("case", "CASE"), case_type=case_type, category=category, priority=priority,
        subject=subject[:200], description=description, complainant=complainant, contact_email=contact_email,
        listing=listing, business=business, against_user=against_user, report=report)
    if case.complainant:
        body = f"Your case number is {case.number}. We will reply here."
        if case_type == "dispute":
            body += " " + DISPUTE_NOTE
        notify(case.complainant, "support", f"We received your {case.get_case_type_display().lower()}", body,
               f"/support/cases/{case.number}")
    return case


def staff_message(case, staff, body, internal=False):
    msg = ComplaintMessage.objects.create(case=case, author=staff, from_staff=True, internal=internal, body=body)
    if not internal:
        if case.first_response_at is None:
            case.first_response_at = msg.created_at
        if case.status in ("new", "assigned"):
            case.status = "investigating"
        case.save(update_fields=["first_response_at", "status", "updated_at"])
        if case.complainant:
            notify(case.complainant, "support", f"Update on case {case.number}", body[:200], f"/support/cases/{case.number}")
    return msg


def user_message(case, user, body):
    if case.status == "closed":
        raise CaseError("This case is closed. Open a new one if you need more help.")
    msg = ComplaintMessage.objects.create(case=case, author=user, from_staff=False, body=body)
    if case.status in ("awaiting_user", "resolved"):
        case.status = "investigating"
        case.save(update_fields=["status", "updated_at"])
    if case.assigned_to:
        notify(case.assigned_to, "staff_alert", f"New reply on case {case.number}", body[:200], f"/admin/cases/{case.number}")
    return msg


def resolve(case, staff, resolution, close=False):
    if not (resolution or "").strip():
        raise CaseError("Write the outcome for the complainant.")
    case.status = "closed" if close else "resolved"
    case.resolution = resolution.strip()
    case.resolved_at = case.resolved_at or timezone.now()
    case.save(update_fields=["status", "resolution", "resolved_at", "updated_at"])
    if case.complainant:
        notify(case.complainant, "support", f"Case {case.number} {case.status}", case.resolution[:200],
               f"/support/cases/{case.number}")
    return case


def hours_to_resolve(case):
    if not case.resolved_at:
        return None
    return round((case.resolved_at - case.created_at).total_seconds() / 3600, 1)
