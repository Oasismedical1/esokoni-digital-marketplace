from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.businesses.models import BusinessMembership
from apps.listings.models import Listing

from ..models import AccountRestriction, ComplaintCase
from ..serializers import AdminUserListSerializer, RestrictionSerializer
from ..services import accounts, audit
from .common import P, bad, paginate

User = get_user_model()


@api_view(["GET"])
@permission_classes([P("users.view")])
def user_list(request):
    """?q= (name, email, phone or id) &type=individual|business|dealer|agent &status=active|suspended|restricted &staff=1"""
    qs = User.objects.all().order_by("-date_joined")
    q = (request.query_params.get("q") or "").strip()
    if q:
        cond = Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(phone_number__icontains=q)
        if q.isdigit():
            cond |= Q(pk=int(q))
        qs = qs.filter(cond)
    t = request.query_params.get("type")
    if t:
        qs = qs.filter(account_type=t)
    st = request.query_params.get("status")
    if st == "suspended":
        qs = qs.filter(is_active=False)
    elif st == "active":
        qs = qs.filter(is_active=True)
    elif st == "restricted":
        ids = accounts.active_restrictions_qs().filter(kind="restricted").values("user_id")
        qs = qs.filter(pk__in=ids)
    if request.query_params.get("staff") in ("1", "true"):
        qs = qs.filter(is_staff=True)
    return paginate(request, qs, AdminUserListSerializer)


@api_view(["GET"])
@permission_classes([P("users.view")])
def user_detail(request, pk):
    u = get_object_or_404(User, pk=pk)
    audit.record(request, "user.viewed", u)  # who looked at whose personal data
    from apps.reports.models import Report
    listings = Listing.objects.filter(seller=u)
    data = AdminUserListSerializer(u).data
    data.update({
        "listings_by_status": dict(listings.order_by().values_list("status").annotate(n=Count("id")).values_list("status", "n")),
        "recent_listings": [{"reference": l.public_reference, "title": l.title, "status": l.status}
                            for l in listings.order_by("-created_at")[:10]],
        "reports_against": Report.objects.filter(reported_user=u).count(),
        "open_reports_against": Report.objects.filter(reported_user=u, status__in=["open", "investigating"]).count(),
        "complaints_against": ComplaintCase.objects.filter(against_user=u).count(),
        "business_memberships": [{"business_id": m.business_id, "business": m.business.name, "role": m.role,
                                  "status": m.status}
                                 for m in BusinessMembership.objects.filter(user=u).select_related("business")],
        "restrictions": RestrictionSerializer(AccountRestriction.objects.filter(user=u), many=True).data,
    })
    return Response(data)


def _act(request, pk, kind):
    target = get_object_or_404(User, pk=pk)
    before = {"status": accounts.account_status(target), "is_active": target.is_active}
    reason = str(request.data.get("reason") or "")
    days = request.data.get("days")
    try:
        if kind == "lift":
            accounts.lift(request.user, target, reason)
        else:
            accounts.apply(request.user, target, kind, reason, int(days) if str(days or "").isdigit() else None)
    except accounts.AccountActionError as exc:
        return bad(exc)
    target.refresh_from_db()
    audit.record(request, f"user.{kind}", target, before=before,
                 after={"status": accounts.account_status(target), "is_active": target.is_active,
                        "days": days or None}, reason=reason)
    return Response(AdminUserListSerializer(target).data)


@api_view(["POST"])
@permission_classes([P("users.manage")])
def suspend(request, pk):
    """{reason, days?} - blank days = until lifted. The user is signed out everywhere."""
    return _act(request, pk, "suspended")


@api_view(["POST"])
@permission_classes([P("users.manage")])
def restrict(request, pk):
    """{reason, days?} - can sign in and browse but cannot post adverts, enquiries or messages."""
    return _act(request, pk, "restricted")


@api_view(["POST"])
@permission_classes([P("users.manage")])
def require_reverification(request, pk):
    return _act(request, pk, "reverify")


@api_view(["POST"])
@permission_classes([P("users.manage")])
def activate(request, pk):
    """{reason} - lifts all current suspensions/restrictions."""
    return _act(request, pk, "lift")
