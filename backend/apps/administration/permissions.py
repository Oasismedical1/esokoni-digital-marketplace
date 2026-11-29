"""Role-based access control for ESOKONI staff.

A person can use the administration API if they are a Django superuser, or they are
staff (is_staff) with an active AdminProfile whose roles include the needed permission.
Plain is_staff alone is NOT enough.
"""
from rest_framework.permissions import BasePermission

PERMISSIONS = {
    "dashboard.view": "See the administration dashboard",
    "users.view": "See user accounts",
    "users.manage": "Suspend, restrict and reactivate ordinary users",
    "users.manage_admins": "Suspend or change administrator accounts",
    "listings.view": "See all advertisements and their history",
    "listings.moderate": "Approve, reject, suspend and reinstate advertisements; decide appeals",
    "listings.bulk": "Bulk moderation",
    "verification.view": "See verification queues",
    "verification.decide": "Approve, reject and suspend seller/business verification",
    "documents.view": "Open private verification documents and complaint evidence",
    "complaints.view": "See complaints, disputes, support tickets and reports",
    "complaints.manage": "Assign, answer, resolve and escalate cases; act on reports",
    "risk.view": "See risk alerts",
    "risk.manage": "Review and close risk alerts",
    "finance.view": "See revenue, invoices and payments",
    "finance.manage": "Refunds, manual grants and confirming merchant-code payments",
    "analytics.view": "See analytics",
    "analytics.export": "Export reports",
    "catalogue.manage": "Manage categories, category fields, locations and prohibited terms",
    "settings.view": "See platform settings",
    "settings.manage": "Change platform settings",
    "staff.manage": "Give or remove administrator roles",
    "audit.view": "See the audit trail",
    "compliance.manage": "Privacy requests and security incidents",
    "communications.view": "See delivery logs, failed messages, provider status and consent records",
    "communications.manage": "Retry/cancel messages, edit message templates and provider settings",
    "content.manage": "Edit homepage banners, notices and information pages",
}

# Default roles (from the Stage 7 plan). Edit them in Django admin > Admin roles.
DEFAULT_ROLES = {
    "super_admin": ("Super Administrator", ["*"]),
    "operations_admin": ("Operations Administrator", [
        "dashboard.view", "users.view", "users.manage", "listings.view", "listings.moderate", "listings.bulk",
        "verification.view", "verification.decide", "documents.view", "complaints.view", "complaints.manage",
        "risk.view", "risk.manage", "finance.view", "analytics.view", "catalogue.manage", "settings.view", "audit.view",
        "communications.view", "communications.manage", "content.manage"]),
    "listing_moderator": ("Listing Moderator", [
        "dashboard.view", "listings.view", "listings.moderate", "complaints.view", "users.view", "risk.view"]),
    "verification_officer": ("Verification Officer", [
        "dashboard.view", "verification.view", "verification.decide", "documents.view", "users.view"]),
    "finance_officer": ("Finance Officer", ["dashboard.view", "finance.view", "finance.manage", "analytics.view"]),
    "support_officer": ("Customer Support Officer", [
        "dashboard.view", "complaints.view", "complaints.manage", "users.view", "listings.view", "documents.view",
        "communications.view"]),
    "compliance_officer": ("Compliance Officer", [
        "dashboard.view", "audit.view", "compliance.manage", "users.view", "settings.view", "documents.view",
        "communications.view"]),
    "analytics_officer": ("Analytics Officer", ["dashboard.view", "analytics.view", "analytics.export"]),
}


def admin_permissions(user):
    """Set of permission codes the user holds ('*' means everything)."""
    if not user or not user.is_authenticated or not user.is_active:
        return set()
    if user.is_superuser:
        return {"*"}
    if not user.is_staff:
        return set()
    from .models import AdminProfile
    perms = set()
    profile = AdminProfile.objects.filter(user=user, is_active=True).prefetch_related("roles").first()
    if profile:
        for role in profile.roles.all():
            perms.update(role.permissions or [])
    return perms


def has_admin_perm(user, code):
    perms = admin_permissions(user)
    return "*" in perms or code in perms


def is_platform_admin(user):
    return bool(admin_permissions(user))


class AdminPermission(BasePermission):
    """Use as AdminPermission.require("listings.moderate")."""
    code = None
    message = "You do not have permission for this administrative action."

    def has_permission(self, request, view):
        code = self.code
        per_action = getattr(view, "admin_permissions", None)
        if per_action:
            code = per_action.get(getattr(view, "action", None), per_action.get("*", code))
        if not (bool(code) and has_admin_perm(request.user, code)):
            return False
        from apps.security.permissions import MESSAGE, two_factor_ok
        if not two_factor_ok(request):
            self.message = MESSAGE
            return False
        return True

    @classmethod
    def require(cls, code):
        return type(f"AdminPermission_{code.replace('.', '_')}", (cls,), {"code": code})
