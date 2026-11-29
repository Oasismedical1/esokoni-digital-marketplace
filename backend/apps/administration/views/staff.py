from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from ..models import AdminActionLog, AdminProfile, AdminRole
from ..permissions import PERMISSIONS, has_admin_perm
from ..serializers import AuditSerializer, RoleSerializer, StaffSerializer
from ..services import audit
from .common import P, bad, paginate

User = get_user_model()


@api_view(["GET"])
@permission_classes([P("staff.manage")])
def roles(request):
    return Response({"roles": RoleSerializer(AdminRole.objects.all(), many=True).data, "permissions": PERMISSIONS})


@api_view(["GET", "POST"])
@permission_classes([P("staff.manage")])
def staff_list(request):
    """POST {user_id, roles: [codes], title} - make an existing user an administrator."""
    if request.method == "GET":
        return Response(StaffSerializer(AdminProfile.objects.select_related("user").prefetch_related("roles"), many=True).data)
    user = get_object_or_404(User, pk=request.data.get("user_id"))
    codes = list(request.data.get("roles") or [])
    found = list(AdminRole.objects.filter(code__in=codes))
    if not found or len(found) != len(set(codes)):
        return bad("Give one or more valid role codes.")
    if any("*" in (r.permissions or []) for r in found) and not request.user.is_superuser:
        return bad("Only a superuser can create Super Administrators.", 403)
    profile, _ = AdminProfile.objects.get_or_create(user=user, defaults={"created_by": request.user})
    before = {"roles": list(profile.roles.values_list("code", flat=True)), "is_staff": user.is_staff}
    profile.roles.set(found)
    profile.title = str(request.data.get("title") or profile.title)[:120]
    profile.is_active = True
    profile.save()
    if not user.is_staff:
        user.is_staff = True
        user.save(update_fields=["is_staff"])
    audit.record(request, "staff.roles_set", ("user", user.pk, user.email), before=before,
                 after={"roles": [r.code for r in found], "is_staff": True})
    return Response(StaffSerializer(profile).data, status=201)


@api_view(["POST"])
@permission_classes([P("staff.manage")])
def staff_deactivate(request, pk):
    """{reason} - removes administrator access (the ordinary account stays)."""
    profile = get_object_or_404(AdminProfile, pk=pk)
    if profile.user_id == request.user.id:
        return bad("You cannot remove your own access.")
    if not has_admin_perm(request.user, "users.manage_admins"):
        return bad("Only senior administrators can remove administrator access.", 403)
    if profile.user.is_superuser and not request.user.is_superuser:
        return bad("Only a superuser can change a superuser.", 403)
    reason = str(request.data.get("reason") or "").strip()
    if not reason:
        return bad("A reason is required.")
    profile.is_active = False
    profile.save(update_fields=["is_active", "updated_at"])
    u = profile.user
    u.is_staff = False
    u.save(update_fields=["is_staff"])
    audit.record(request, "staff.deactivated", ("user", u.pk, u.email), before={"is_staff": True},
                 after={"is_staff": False}, reason=reason)
    return Response(StaffSerializer(profile).data)


@api_view(["GET"])
@permission_classes([P("audit.view")])
def audit_log(request):
    """?action= &actor= (email) &target_type= &target_id="""
    qs = AdminActionLog.objects.all()
    for key, field in (("action", "action__startswith"), ("actor", "actor_email__icontains"),
                       ("target_type", "target_type"), ("target_id", "target_id")):
        if request.query_params.get(key):
            qs = qs.filter(**{field: request.query_params[key]})
    return paginate(request, qs, AuditSerializer)
