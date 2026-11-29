from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.listings import services as listing_services
from apps.listings.models import Listing
from apps.listings.serializers import ModerationListingSerializer

from ..models import ListingAppeal, ListingFlag, ProhibitedTerm
from ..serializers import AppealSerializer, FlagSerializer, ProhibitedTermSerializer
from ..services import audit
from ..services import moderation as mod
from .common import P, bad, paginate

SNAP = ["status", "title", "price", "review_notes", "is_featured"]
CARD = ("category", "district", "town", "locality", "seller", "business")


@api_view(["GET"])
@permission_classes([P("listings.view")])
def listing_list(request):
    """?status=pending|published|rejected|suspended|expired|sold|draft|flagged|reported|all  &q= &seller= &category="""
    st = request.query_params.get("status", "pending")
    qs = Listing.objects.select_related(*CARD).prefetch_related("photos", "field_values__field", "moderation_logs__actor")
    if st == "flagged":
        qs = qs.filter(Exists(ListingFlag.objects.filter(listing=OuterRef("pk"), is_resolved=False)))
    elif st == "reported":
        from apps.reports.models import Report
        qs = qs.filter(Exists(Report.objects.filter(listing=OuterRef("pk"), status__in=["open", "investigating"])))
    elif st != "all":
        qs = qs.filter(status=st)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(public_reference__iexact=q) | Q(seller__email__icontains=q))
    if str(request.query_params.get("seller") or "").isdigit():
        qs = qs.filter(seller_id=int(request.query_params["seller"]))
    cat = request.query_params.get("category")
    if cat:
        qs = qs.filter(category__slug=cat) if not str(cat).isdigit() else qs.filter(category_id=int(cat))
    qs = qs.order_by("submitted_at", "created_at") if st == "pending" else qs.order_by("-updated_at")
    return paginate(request, qs, ModerationListingSerializer, context={"request": request})


@api_view(["GET"])
@permission_classes([P("listings.view")])
def listing_detail(request, ref):
    listing = get_object_or_404(Listing, public_reference=ref)
    data = ModerationListingSerializer(listing, context={"request": request}).data
    data["flags"] = FlagSerializer(listing.flags.all(), many=True).data
    data["appeals"] = AppealSerializer(listing.appeals.all(), many=True).data
    from apps.reports.models import Report
    data["reports"] = [{"id": r.id, "reason": r.get_reason_display(), "status": r.status, "details": r.details}
                       for r in Report.objects.filter(listing=listing)]
    data["rejection_reasons"] = mod.REJECTION_REASONS
    return Response(data)


def _decide(request, listing, action):
    before = audit.snapshot(listing, SNAP)
    note = str(request.data.get("note") or request.data.get("reason") or "")
    try:
        if action == "approve":
            listing_services.approve(listing, request.user, note)
        elif action == "reject":
            mod.reject_with_reason(listing, request.user, str(request.data.get("reason_code") or ""), note)
        elif action == "suspend":
            listing_services.suspend(listing, request.user, note)
        elif action == "reinstate":
            if listing.status != "suspended":
                raise listing_services.ListingActionError("Only suspended adverts can be reinstated.")
            listing_services.approve(listing, request.user, note or "Reinstated")
    except listing_services.ListingActionError as exc:
        return str(exc)
    listing.refresh_from_db()
    audit.record(request, f"listing.{action}", ("listing", listing.public_reference, listing.title),
                 before=before, after=audit.snapshot(listing, SNAP), reason=note)
    return None


def _single(action):
    @api_view(["POST"])
    @permission_classes([P("listings.moderate")])
    def view(request, ref):
        listing = get_object_or_404(Listing, public_reference=ref)
        err = _decide(request, listing, action)
        if err:
            return bad(err)
        return Response(ModerationListingSerializer(listing, context={"request": request}).data)
    view.__name__ = f"listing_{action}"
    return view


approve = _single("approve")
reject = _single("reject")      # {reason_code, note}
suspend = _single("suspend")    # {note}
reinstate = _single("reinstate")


@api_view(["POST"])
@permission_classes([P("listings.bulk")])
def bulk(request):
    """{action: approve|reject|suspend, references: [...], reason_code?, note?} (max 100)."""
    action = request.data.get("action")
    if action not in ("approve", "reject", "suspend"):
        return bad("action must be approve, reject or suspend")
    if not request.user.is_superuser:
        from ..permissions import has_admin_perm
        if not has_admin_perm(request.user, "listings.moderate"):
            return bad("Not allowed.", 403)
    refs = list(request.data.get("references") or [])[:100]
    done, failed = [], {}
    for listing in Listing.objects.filter(public_reference__in=refs):
        err = _decide(request, listing, action)
        if err:
            failed[listing.public_reference] = err
        else:
            done.append(listing.public_reference)
    return Response({"done": done, "failed": failed})


@api_view(["POST"])
@permission_classes([P("listings.moderate")])
def resolve_flag(request, pk):
    f = get_object_or_404(ListingFlag, pk=pk)
    f.is_resolved = True
    f.save(update_fields=["is_resolved"])
    audit.record(request, "listing.flag_resolved", ("listing", f.listing.public_reference, f.get_kind_display()),
                 reason=str(request.data.get("note") or ""))
    return Response({"resolved": True})


@api_view(["GET"])
@permission_classes([P("listings.view")])
def appeal_list(request):
    st = request.query_params.get("status", "open")
    qs = ListingAppeal.objects.select_related("listing", "seller")
    if st != "all":
        qs = qs.filter(status=st)
    return paginate(request, qs, AppealSerializer)


@api_view(["POST"])
@permission_classes([P("listings.moderate")])
def appeal_decide(request, pk):
    """{accept: true|false, note}"""
    appeal = get_object_or_404(ListingAppeal, pk=pk)
    accept = str(request.data.get("accept", "")).lower() in ("1", "true", "yes")
    before = {"listing_status": appeal.listing.status}
    try:
        mod.decide_appeal(appeal, request.user, accept, str(request.data.get("note") or ""))
    except (mod.AppealError, listing_services.ListingActionError) as exc:
        return bad(exc)
    appeal.listing.refresh_from_db()
    audit.record(request, f"appeal.{'accept' if accept else 'decline'}",
                 ("listing", appeal.listing.public_reference, appeal.listing.title), before=before,
                 after={"listing_status": appeal.listing.status}, reason=appeal.decision_note)
    return Response(AppealSerializer(appeal).data)


@api_view(["GET", "POST"])
@permission_classes([P("catalogue.manage")])
def prohibited_terms(request):
    if request.method == "GET":
        return Response(ProhibitedTermSerializer(ProhibitedTerm.objects.order_by("term"), many=True).data)
    ser = ProhibitedTermSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    t = ser.save()
    audit.record(request, "rules.prohibited_term_added", t, after=ser.data)
    return Response(ser.data, status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([P("catalogue.manage")])
def prohibited_term_detail(request, pk):
    t = get_object_or_404(ProhibitedTerm, pk=pk)
    before = ProhibitedTermSerializer(t).data
    if request.method == "DELETE":
        audit.record(request, "rules.prohibited_term_removed", t, before=before)
        t.delete()
        return Response(status=204)
    ser = ProhibitedTermSerializer(t, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save()
    audit.record(request, "rules.prohibited_term_changed", t, before=before, after=ser.data)
    return Response(ser.data)
