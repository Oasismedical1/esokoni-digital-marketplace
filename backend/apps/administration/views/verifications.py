from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.businesses.models import Business, BusinessStatus, BusinessVerificationHistory

from ..models import SellerVerification, VerificationDocument
from ..serializers import SellerVerificationSerializer
from ..services import audit
from ..services import verification as ver
from .common import P, bad, private_file

BUSINESS_DECISIONS = {
    "under_review": (BusinessStatus.UNDER_REVIEW, {BusinessStatus.PENDING}),
    "request_documents": (BusinessStatus.NEEDS_DOCUMENTS, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW}),
    "approve": (BusinessStatus.VERIFIED, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW, BusinessStatus.SUSPENDED}),
    "reject": (BusinessStatus.REJECTED, {BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW, BusinessStatus.NEEDS_DOCUMENTS}),
    "suspend": (BusinessStatus.SUSPENDED, {BusinessStatus.VERIFIED, BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW,
                                           BusinessStatus.NEEDS_DOCUMENTS}),
}


def _business_row(b):
    return {"queue_id": f"business-{b.id}", "type": "business", "business_type": b.business_type, "name": b.name,
            "status": b.status, "owner_email": b.owner.email, "documents": b.documents.count(),
            "updated_at": b.updated_at}


def _person_row(v):
    return {"queue_id": f"person-{v.id}", "type": v.kind, "name": v.user.full_name or v.user.email, "status": v.status,
            "owner_email": v.user.email, "documents": v.documents.count(), "updated_at": v.submitted_at or v.created_at}


@api_view(["GET"])
@permission_classes([P("verification.view")])
def queue(request):
    """One queue for everyone. ?type=business|individual|dealer|agent|property_agent &status=pending (default)
    'pending' means waiting for staff: pending or under review."""
    t = request.query_params.get("type")
    st = request.query_params.get("status", "pending")
    rows = []
    if t in (None, "", "business"):
        qs = Business.objects.select_related("owner")
        if st == "pending":
            qs = qs.filter(status__in=[BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW])
        elif st != "all":
            qs = qs.filter(status=st)
        rows += [_business_row(b) for b in qs[:200]]
    if t != "business":
        qs = SellerVerification.objects.select_related("user")
        if t:
            qs = qs.filter(kind=t)
        if st == "pending":
            qs = qs.filter(status__in=["pending", "under_review"])
        elif st != "all":
            qs = qs.filter(status=st)
        rows += [_person_row(v) for v in qs[:200]]
    rows.sort(key=lambda r: r["updated_at"] or timezone.now())
    return Response(rows)


@api_view(["GET"])
@permission_classes([P("verification.view")])
def person_detail(request, pk):
    v = get_object_or_404(SellerVerification, pk=pk)
    return Response(SellerVerificationSerializer(v).data)


@api_view(["POST"])
@permission_classes([P("verification.decide")])
def person_decide(request, pk):
    """{action: under_review|request_documents|approve|reject|suspend, reason}"""
    v = get_object_or_404(SellerVerification, pk=pk)
    action = str(request.data.get("action") or "")
    reason = str(request.data.get("reason") or "")
    try:
        old = ver.decide(v, request.user, action, reason)
    except ver.VerificationError as exc:
        return bad(exc)
    audit.record(request, f"verification.person.{action}", ("sellerverification", v.pk, f"{v.user.email} ({v.kind})"),
                 before={"status": old}, after={"status": v.status}, reason=reason)
    return Response(SellerVerificationSerializer(v).data)


@api_view(["POST"])
@permission_classes([P("verification.decide")])
def business_decide(request, pk):
    """Same decisions for businesses; suspending also takes the business's adverts down."""
    b = get_object_or_404(Business, pk=pk)
    action = str(request.data.get("action") or "")
    reason = str(request.data.get("reason") or "").strip()
    if action not in BUSINESS_DECISIONS:
        return bad("action must be one of: " + ", ".join(BUSINESS_DECISIONS))
    new, allowed = BUSINESS_DECISIONS[action]
    if action in ("request_documents", "reject", "suspend") and not reason:
        return bad("A reason is required.")
    if b.status not in allowed:
        return bad(f"Cannot {action.replace('_', ' ')} a business that is {b.get_status_display().lower()}.")
    old = b.status
    b.status = new
    b.rejection_reason = reason if action in ("reject", "request_documents") else ""
    if action == "approve":
        b.verified_at = timezone.now()
        b.verified_by = request.user
    b.save()
    BusinessVerificationHistory.objects.create(business=b, from_status=old, to_status=new, reason=reason,
                                               decided_by=request.user)
    from apps.businesses import services as biz_services
    from apps.notifications.services import notify
    if action == "suspend":
        biz_services.hold_business_listings(b, request.user, reason)
    else:
        if action == "approve" and old == BusinessStatus.SUSPENDED:
            biz_services.release_business_listings(b, request.user)
        notify(b.owner, "verification", f"{b.name}: verification {b.get_status_display().lower()}", reason or "Thank you.",
               f"/businesses/{b.id}")
    audit.record(request, f"verification.business.{action}", b, before={"status": old}, after={"status": new},
                 reason=reason)
    return Response(_business_row(b))


@api_view(["GET"])
@permission_classes([P("documents.view")])
def person_document(request, doc_id):
    d = get_object_or_404(VerificationDocument, pk=doc_id)
    audit.record(request, "document.viewed", ("verificationdocument", d.pk, d.original_name))
    return private_file(d.file, d.original_name, d.content_type)
