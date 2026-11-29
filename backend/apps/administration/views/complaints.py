from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from ..models import ComplaintCase, ComplaintEvidence
from ..permissions import has_admin_perm
from ..serializers import StaffCaseSerializer
from ..services import audit
from ..services import complaints as svc
from .common import P, bad, paginate, private_file

User = get_user_model()


@api_view(["GET"])
@permission_classes([P("complaints.view")])
def case_list(request):
    """?status=open (default: not resolved/closed) | <status> | all  &type= &priority= &mine=1 &q="""
    qs = ComplaintCase.objects.select_related("complainant", "assigned_to", "listing")
    st = request.query_params.get("status", "open")
    if st == "open":
        qs = qs.exclude(status__in=["resolved", "closed"])
    elif st != "all":
        qs = qs.filter(status=st)
    for key, field in (("type", "case_type"), ("priority", "priority"), ("category", "category")):
        if request.query_params.get(key):
            qs = qs.filter(**{field: request.query_params[key]})
    if request.query_params.get("mine") in ("1", "true"):
        qs = qs.filter(assigned_to=request.user)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(number__iexact=q) | Q(subject__icontains=q) | Q(complainant__email__icontains=q) |
                       Q(contact_email__icontains=q))
    order = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
    rows = sorted(qs[:500], key=lambda c: (order.get(c.priority, 9), c.created_at))
    return paginate(request, rows, StaffCaseSerializer)


def _case(number):
    return get_object_or_404(ComplaintCase, number=number)


@api_view(["GET"])
@permission_classes([P("complaints.view")])
def case_detail(request, number):
    return Response(StaffCaseSerializer(_case(number)).data)


@api_view(["POST"])
@permission_classes([P("complaints.manage")])
def assign(request, number):
    """{user_id, priority?} - assign to a staff member who can handle complaints."""
    case = _case(number)
    officer = get_object_or_404(User, pk=request.data.get("user_id"))
    if not has_admin_perm(officer, "complaints.manage"):
        return bad("That person cannot handle complaints.")
    before = {"assigned_to": case.assigned_to_id, "priority": case.priority, "status": case.status}
    case.assigned_to = officer
    if request.data.get("priority") in dict(ComplaintCase.PRIORITIES):
        case.priority = request.data["priority"]
    if case.status == "new":
        case.status = "assigned"
    case.save()
    audit.record(request, "case.assign", case, before=before,
                 after={"assigned_to": officer.pk, "priority": case.priority, "status": case.status})
    from apps.notifications.services import notify
    notify(officer, "staff_alert", f"Case {case.number} assigned to you", case.subject, f"/admin/cases/{case.number}")
    return Response(StaffCaseSerializer(case).data)


@api_view(["POST"])
@permission_classes([P("complaints.manage")])
def message(request, number):
    """{body, internal: true|false, awaiting_user?: true}"""
    case = _case(number)
    body = str(request.data.get("body") or "").strip()
    if not body:
        return bad("Write a message.")
    internal = str(request.data.get("internal", "")).lower() in ("1", "true", "yes")
    svc.staff_message(case, request.user, body, internal=internal)
    if not internal and str(request.data.get("awaiting_user", "")).lower() in ("1", "true", "yes"):
        case.status = "awaiting_user"
        case.save(update_fields=["status", "updated_at"])
    return Response(StaffCaseSerializer(case).data, status=201)


@api_view(["POST"])
@permission_classes([P("complaints.manage")])
def escalate(request, number):
    case = _case(number)
    reason = str(request.data.get("reason") or "").strip()
    if not reason:
        return bad("Give a reason.")
    before = {"status": case.status, "priority": case.priority}
    case.status = "escalated"
    case.priority = "urgent" if case.priority in ("high", "urgent") else "high"
    case.save(update_fields=["status", "priority", "updated_at"])
    svc.staff_message(case, request.user, f"Escalated: {reason}", internal=True)
    audit.record(request, "case.escalate", case, before=before, after={"status": case.status, "priority": case.priority},
                 reason=reason)
    return Response(StaffCaseSerializer(case).data)


@api_view(["POST"])
@permission_classes([P("complaints.manage")])
def resolve(request, number):
    """{resolution, close?: true} - the resolution text is sent to the complainant."""
    case = _case(number)
    before = {"status": case.status}
    try:
        svc.resolve(case, request.user, str(request.data.get("resolution") or ""),
                    close=str(request.data.get("close", "")).lower() in ("1", "true", "yes"))
    except svc.CaseError as exc:
        return bad(exc)
    audit.record(request, "case.resolve", case, before=before, after={"status": case.status}, reason=case.resolution)
    return Response(StaffCaseSerializer(case).data)


@api_view(["GET"])
@permission_classes([P("documents.view")])
def evidence_file(request, evidence_id):
    e = get_object_or_404(ComplaintEvidence, pk=evidence_id)
    audit.record(request, "evidence.viewed", ("complaintevidence", e.pk, e.original_name))
    return private_file(e.file, e.original_name, e.content_type)
