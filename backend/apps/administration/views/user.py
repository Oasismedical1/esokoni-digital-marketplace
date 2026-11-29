"""Endpoints for ordinary users: advert appeals, identity verification and support cases."""
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.businesses.documents import DocumentRejected, check_document
from apps.core.throttles import ReportThrottle
from apps.listings.models import Listing

from ..models import ComplaintCase, ComplaintEvidence, SellerVerification, VerificationDocument
from ..serializers import AppealSerializer, CaseSerializer, SellerVerificationSerializer
from ..services import complaints as case_svc
from ..services import moderation as mod
from ..services import verification as ver
from .common import bad

MAX_EVIDENCE = 5


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def listing_appeal(request, ref):
    """POST /my/listings/<ref>/appeal/ {message} - ask for a rejected/suspended advert to be reviewed again."""
    listing = get_object_or_404(Listing, public_reference=ref, seller=request.user)
    try:
        appeal = mod.open_appeal(listing, request.user, str(request.data.get("message") or ""))
    except mod.AppealError as exc:
        return bad(exc)
    return Response(AppealSerializer(appeal).data, status=201)


# ---------------- identity verification ----------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def my_verification(request):
    """GET my verifications. POST {kind: individual|dealer|agent|property_agent, notes} to start one."""
    if request.method == "GET":
        qs = SellerVerification.objects.filter(user=request.user)
        return Response({"verified": ver.is_identity_verified(request.user),
                         "verifications": SellerVerificationSerializer(qs, many=True).data})
    kind = str(request.data.get("kind") or "individual")
    if kind not in dict(SellerVerification.KINDS):
        return bad("Unknown verification type.")
    v, _ = SellerVerification.objects.get_or_create(user=request.user, kind=kind)
    if "notes" in request.data:
        v.notes_from_user = str(request.data.get("notes") or "")[:2000]
        v.save(update_fields=["notes_from_user"])
    return Response(SellerVerificationSerializer(v).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def my_verification_document(request, kind):
    """Upload a document (PDF/JPG/PNG, max 10 MB). Stored privately; only verification staff can open it."""
    v = get_object_or_404(SellerVerification, user=request.user, kind=kind)
    if v.status in ("pending", "under_review", "verified"):
        return bad("Documents cannot be changed while under review or verified.")
    upload = request.FILES.get("file")
    if not upload:
        return bad("Choose a file.")
    try:
        ctype, safe = check_document(upload)
    except DocumentRejected as exc:
        return bad(exc)
    original = (upload.name or "")[:255]
    upload.name = safe
    doc_type = str(request.data.get("doc_type") or "national_id")
    if doc_type not in dict(VerificationDocument.DOC_TYPES):
        doc_type = "other"
    VerificationDocument.objects.create(verification=v, doc_type=doc_type, file=upload, original_name=original,
                                        content_type=ctype, size=upload.size or 0)
    return Response(SellerVerificationSerializer(v).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def my_verification_submit(request, kind):
    v = get_object_or_404(SellerVerification, user=request.user, kind=kind)
    try:
        ver.submit(v)
    except ver.VerificationError as exc:
        return bad(exc)
    return Response(SellerVerificationSerializer(v).data)


# ---------------- support cases ----------------

def _case_targets(data):
    listing = business = against = None
    ref = data.get("listing")
    if ref:
        listing = Listing.objects.filter(public_reference=str(ref)).first()
        if listing:
            against = listing.seller
            business = listing.business
    if data.get("business") and str(data["business"]).isdigit() and business is None:
        from apps.businesses.models import Business
        business = Business.objects.filter(pk=int(data["business"])).first()
        against = against or (business.owner if business else None)
    if data.get("against_user") and str(data["against_user"]).isdigit() and against is None:
        from django.contrib.auth import get_user_model
        against = get_user_model().objects.filter(pk=int(data["against_user"])).first()
    return listing, business, against


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([ReportThrottle])
def my_cases(request):
    """GET my cases. POST {case_type: complaint|dispute|support, category, subject, description, listing?, business?, against_user?}"""
    if request.method == "GET":
        return Response(CaseSerializer(ComplaintCase.objects.filter(complainant=request.user), many=True).data)
    ctype = str(request.data.get("case_type") or "complaint")
    if ctype not in ("complaint", "dispute", "support"):
        return bad("case_type must be complaint, dispute or support.")
    category = str(request.data.get("category") or "other")
    if category not in dict(ComplaintCase.CATEGORIES):
        return bad("Unknown category.")
    subject = str(request.data.get("subject") or "").strip()
    description = str(request.data.get("description") or "").strip()
    if len(subject) < 5 or len(description) < 20:
        return bad("Give a short subject and describe what happened (at least 20 characters).")
    listing, business, against = _case_targets(request.data)
    if against is not None and against.pk == request.user.pk:
        return bad("You cannot open a complaint against yourself.")
    case = case_svc.open_case(case_type=ctype, category=category, subject=subject, description=description,
                              complainant=request.user, listing=listing, business=business, against_user=against)
    data = CaseSerializer(case).data
    if ctype == "dispute":
        data["note"] = case_svc.DISPUTE_NOTE
    return Response(data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_case_detail(request, number):
    case = get_object_or_404(ComplaintCase, number=number, complainant=request.user)
    return Response(CaseSerializer(case).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def my_case_message(request, number):
    case = get_object_or_404(ComplaintCase, number=number, complainant=request.user)
    body = str(request.data.get("body") or "").strip()
    if not body:
        return bad("Write a message.")
    try:
        case_svc.user_message(case, request.user, body)
    except case_svc.CaseError as exc:
        return bad(exc)
    return Response(CaseSerializer(case).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def my_case_evidence(request, number):
    """Attach evidence (PDF/JPG/PNG, max 10 MB, up to 5 files). Stored privately."""
    case = get_object_or_404(ComplaintCase, number=number, complainant=request.user)
    if case.evidence.count() >= MAX_EVIDENCE:
        return bad(f"Up to {MAX_EVIDENCE} files per case.")
    upload = request.FILES.get("file")
    if not upload:
        return bad("Choose a file.")
    try:
        ctype, safe = check_document(upload)
    except DocumentRejected as exc:
        return bad(exc)
    original = (upload.name or "")[:255]
    upload.name = safe
    ComplaintEvidence.objects.create(case=case, uploaded_by=request.user, file=upload, original_name=original,
                                     content_type=ctype, size=upload.size or 0)
    return Response(CaseSerializer(case).data, status=201)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ReportThrottle])
def account_appeal(request):
    """For people who cannot sign in (suspended): {email, message}. Creates an appeal case.
    The reply is always the same, so this cannot be used to find out which emails have accounts."""
    from django.contrib.auth import get_user_model
    email = str(request.data.get("email") or "").strip().lower()
    message = str(request.data.get("message") or "").strip()
    if "@" not in email or len(message) < 20:
        return bad("Give your account email and explain your appeal (at least 20 characters).")
    user = get_user_model().objects.filter(email__iexact=email).first()
    if user is not None and not ComplaintCase.objects.filter(complainant=user, case_type="appeal").exclude(
            status__in=["resolved", "closed"]).exists():
        case_svc.open_case(case_type="appeal", category="account", subject=f"Account appeal from {email}",
                           description=message, complainant=user, contact_email=email)
    return Response({"detail": "Thank you. If an account uses this email, our team will review the appeal and reply by email."},
                    status=201)
