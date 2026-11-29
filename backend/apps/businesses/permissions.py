from rest_framework.permissions import BasePermission, IsAuthenticated
from .models import BusinessMembership, MembershipRole, MembershipStatus

def get_membership(business, user):
    if not user or not user.is_authenticated: return None
    return BusinessMembership.objects.filter(business=business, user=user, status=MembershipStatus.ACTIVE).first()

def can_manage_listings(business, user):
    m = get_membership(business, user)
    return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.MANAGER, MembershipRole.LISTING_MANAGER])

def can_manage_business(business, user):
    m = get_membership(business, user)
    return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN])

def can_manage_staff(business, user):
    m = get_membership(business, user)
    return bool(m and m.role in [MembershipRole.OWNER, MembershipRole.ADMIN])

class IsBusinessMember(BasePermission):
    def has_object_permission(self, request, view, obj):
        return get_membership(obj, request.user) is not None or request.user.is_staff
