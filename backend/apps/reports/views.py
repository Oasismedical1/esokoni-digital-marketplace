from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated

from apps.security.permissions import IsAdminUser  # staff + two-factor (Stage 8B)
from rest_framework.response import Response

from apps.businesses.models import Business
from apps.core.throttles import ReportThrottle
from apps.listings import services as listing_services
from apps.listings.models import Listing
from apps.messaging.models import Conversation
from apps.notifications.services import notify

from .models import Report
from .serializers import MyReportSerializer, ReportCreateSerializer, StaffReportSerializer

User = get_user_model()


def _resolve_target(user, target_type, target):
    """Returns the kwargs that point a Report at its target, or raises LookupError."""
    t = str(target).strip()
    if target_type == "listing":
        listing = Listing.objects.filter(public_reference=t).first()
        if not listing:
            raise LookupError("Advert not found.")
        if listing.seller_id == user.id:
            raise LookupError("You cannot report your own advert.")
        return {"listing": listing, "reported_user": listing.seller, "business": listing.business}
    if target_type == "user":
        other = User.objects.filter(pk=int(t)).first() if t.isdigit() else None
        if not other:
            raise LookupError("User not found.")
        if other.id == user.id:
            raise LookupError("You cannot report yourself.")
        return {"reported_user": other}
    if target_type == "business":
        b = (Business.objects.filter(pk=int(t)) if t.isdigit() else Business.objects.filter(slug=t)).first()
        if not b:
            raise LookupError("Business not found.")
        return {"business": b, "reported_user": b.owner}
    if target_type == "conversation":
        conv = Conversation.objects.filter(pk=int(t)).filter(Q(buyer=user) | Q(seller=user)).first() if t.isdigit() else None
        if not conv:
            raise LookupError("Conversation not found.")
        other = conv.seller if conv.buyer_id == user.id else conv.buyer
        return {"conversation": conv, "reported_user": other, "listing": conv.listing}
    raise LookupError("Unknown report type.")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([ReportThrottle])
def create_report(request):
    ser = ReportCreateSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    try:
        target = _resolve_target(request.user, d["target_type"], d["target"])
    except (LookupError, ValueError) as exc:
        return Response({"target": [str(exc)]}, status=400)
    main_key = {"listing": "listing", "user": "reported_user", "business": "business",
                "conversation": "conversation"}[d["target_type"]]
    dup = Report.objects.filter(reporter=request.user, target_type=d["target_type"],
                                status__in=["open", "investigating"], **{main_key: target[main_key]})
    if dup.exists():
        return Response({"detail": "You have already reported this. We are looking into it."}, status=400)
    report = Report.objects.create(reporter=request.user, target_type=d["target_type"], reason=d["reason"],
                                   details=d.get("details", ""), **target)
    for staff in User.objects.filter(is_staff=True, is_active=True)[:20]:
        notify(staff, "staff_alert", f"New report: {report.get_reason_display()}", report.target_label,
               f"/moderation/reports/{report.id}")
    return Response(MyReportSerializer(report).data, status=201)


class MyReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET /reports/mine/ - the reports I made and what happened."""
    permission_classes = [IsAuthenticated]
    serializer_class = MyReportSerializer

    def get_queryset(self):
        return Report.objects.filter(reporter=self.request.user).select_related("listing", "business", "reported_user")


class StaffReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Staff: GET /moderation/reports/?status=open, then investigate / resolve."""
    from apps.administration.permissions import AdminPermission as _AP
    permission_classes = [_AP]
    admin_permissions = {"list": "complaints.view", "retrieve": "complaints.view", "*": "complaints.manage"}
    serializer_class = StaffReportSerializer

    def get_queryset(self):
        qs = Report.objects.select_related("listing", "business", "reported_user", "reporter")
        st = self.request.query_params.get("status", "open")
        if st != "all":
            qs = qs.filter(status=st)
        return qs.order_by("created_at") if st == "open" else qs

    @action(detail=True, methods=["post"])
    def investigate(self, request, pk=None):
        r = self.get_object()
        if r.status == "resolved":
            return Response({"detail": "Already resolved."}, status=400)
        r.status = "investigating"
        r.handled_by = request.user
        r.admin_notes = (r.admin_notes + "\n" + str(request.data.get("note") or "")).strip()
        r.save()
        if r.reporter:
            notify(r.reporter, "report_update", "We are looking into your report", r.target_label, f"/reports/{r.id}")
        return Response(StaffReportSerializer(r).data)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """outcome = no_violation | ad_edited | ad_suspended | ad_removed | seller_warned |
        seller_suspended | escalated.  note = shown to the reporter."""
        r = self.get_object()
        if r.status == "resolved":
            return Response({"detail": "Already resolved."}, status=400)
        outcome = request.data.get("outcome")
        note = str(request.data.get("note") or "").strip()
        if outcome not in dict(Report.OUTCOMES):
            return Response({"outcome": ["Choose: " + ", ".join(dict(Report.OUTCOMES))]}, status=400)
        reason = f"Report #{r.id}: {r.get_reason_display()}" + (f" - {note}" if note else "")
        actions = []
        try:
            if outcome in ("ad_suspended", "ad_removed"):
                if not r.listing:
                    return Response({"detail": "This report is not about an advert."}, status=400)
                if r.listing.status in ("published", "pending"):
                    listing_services.suspend(r.listing, request.user, reason)
                if outcome == "ad_removed":
                    r.listing.status = "archived"
                    r.listing.save(update_fields=["status", "updated_at"])
                actions.append(f"advert {r.listing.public_reference} {outcome.split('_')[1]}")
            elif outcome == "seller_suspended":
                if r.business and r.target_type == "business":
                    from apps.businesses.services import hold_business_listings
                    from apps.businesses.models import BusinessStatus, BusinessVerificationHistory
                    old = r.business.status
                    r.business.status = BusinessStatus.SUSPENDED
                    r.business.save(update_fields=["status", "updated_at"])
                    BusinessVerificationHistory.objects.create(business=r.business, from_status=old,
                                                               to_status=r.business.status, reason=reason,
                                                               decided_by=request.user)
                    hold_business_listings(r.business, request.user, reason)
                    actions.append(f"business {r.business.name} suspended")
                elif r.reported_user:
                    if r.reported_user.is_staff:
                        return Response({"detail": "Staff accounts cannot be suspended here."}, status=400)
                    r.reported_user.is_active = False
                    r.reported_user.save(update_fields=["is_active"])
                    actions.append(f"user {r.reported_user.email} suspended")
            elif outcome == "seller_warned" and r.reported_user:
                notify(r.reported_user, "moderation", "Warning from ESOKONI",
                       note or "A report about your activity was upheld. Please follow the ESOKONI rules.")
                actions.append("warning sent")
        except listing_services.ListingActionError as exc:
            return Response({"detail": str(exc)}, status=400)
        r.status = "resolved" if outcome != "escalated" else "investigating"
        r.outcome = outcome
        r.outcome_note = note
        r.handled_by = request.user
        r.resolved_at = timezone.now() if r.status == "resolved" else None
        if actions:
            r.admin_notes = (r.admin_notes + "\nActions: " + "; ".join(actions)).strip()
        r.save()
        from apps.administration.services import audit
        audit.record(request, f"report.resolve.{outcome}", ("report", r.pk, r.target_label),
                     after={"status": r.status, "outcome": outcome, "actions": actions}, reason=note)
        if r.reporter:
            notify(r.reporter, "report_update", f"Your report: {r.get_outcome_display()}",
                   note or "Thank you for helping keep ESOKONI safe.", f"/reports/{r.id}")
        return Response(StaffReportSerializer(r).data)
