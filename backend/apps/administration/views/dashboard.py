from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.businesses.models import Business, BusinessStatus
from apps.listings.models import Listing

from ..models import ComplaintCase, ListingAppeal, ListingFlag, SellerVerification
from ..permissions import admin_permissions, has_admin_perm
from .common import P


@api_view(["GET"])
@permission_classes([P("dashboard.view")])
def dashboard(request):
    """Headline numbers and the attention list - all from the live database."""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    u = request.user
    data = {
        "my_permissions": sorted(admin_permissions(u)),
        "totals": {
            "users": User.objects.count(),
            "live_adverts": Listing.objects.live().count(),
            "businesses": Business.objects.count(),
            "verified_businesses": Business.objects.filter(status=BusinessStatus.VERIFIED).count(),
        },
        "attention": {},
    }
    a = data["attention"]
    if has_admin_perm(u, "listings.view"):
        a["adverts_pending_review"] = Listing.objects.filter(status="pending").count()
        a["adverts_flagged"] = ListingFlag.objects.filter(is_resolved=False).values("listing").distinct().count()
        a["advert_appeals"] = ListingAppeal.objects.filter(status="open").count()
    if has_admin_perm(u, "verification.view"):
        a["business_verifications"] = Business.objects.filter(
            status__in=[BusinessStatus.PENDING, BusinessStatus.UNDER_REVIEW]).count()
        a["seller_verifications"] = SellerVerification.objects.filter(status__in=["pending", "under_review"]).count()
    if has_admin_perm(u, "complaints.view"):
        from apps.reports.models import Report
        a["open_cases"] = ComplaintCase.objects.exclude(status__in=["resolved", "closed"]).count()
        a["urgent_cases"] = ComplaintCase.objects.filter(priority__in=["high", "urgent"]).exclude(
            status__in=["resolved", "closed"]).count()
        a["open_reports"] = Report.objects.filter(status__in=["open", "investigating"]).count()
    if has_admin_perm(u, "finance.view"):
        from apps.billing.models import PaymentAttempt
        a["payments_to_confirm"] = PaymentAttempt.objects.filter(status="submitted").count()
        a["payments_needing_review"] = PaymentAttempt.objects.filter(status="invalid").count()
    return Response(data)
