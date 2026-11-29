"""Suspending, restricting and reactivating user accounts. Nothing is deleted."""
from datetime import timedelta

from django.utils import timezone

from apps.notifications.services import notify

from ..models import AccountRestriction
from ..permissions import has_admin_perm, is_platform_admin


class AccountActionError(Exception):
    pass


def active_restrictions_qs():
    now = timezone.now()
    return AccountRestriction.objects.filter(lifted_at__isnull=True).exclude(ends_at__lte=now)


def active_restrictions(user, kind=None):
    now = timezone.now()
    qs = AccountRestriction.objects.filter(user=user, lifted_at__isnull=True).exclude(ends_at__lte=now)
    return qs.filter(kind=kind) if kind else qs


def is_restricted(user):
    """Restricted (or suspended) users may not post adverts, enquiries or messages."""
    if user is None or not getattr(user, "pk", None):
        return False
    return active_restrictions(user).filter(kind__in=["restricted", "suspended", "deactivated"]).exists()


def account_status(user):
    if not user.is_active:
        r = active_restrictions(user).filter(kind__in=["suspended", "deactivated"]).first()
        return r.kind if r else "suspended"
    if active_restrictions(user, "restricted").exists():
        return "restricted"
    if active_restrictions(user, "reverify").exists():
        return "pending_verification"
    return "active"


def _check_can_act(actor, target):
    if target.pk == actor.pk:
        raise AccountActionError("You cannot change your own account here.")
    if target.is_superuser and not actor.is_superuser:
        raise AccountActionError("Only a superuser can act on a superuser account.")
    if (target.is_staff or is_platform_admin(target)) and not has_admin_perm(actor, "users.manage_admins"):
        raise AccountActionError("Only senior administrators can act on administrator accounts.")


def apply(actor, target, kind, reason, days=None):
    if not (reason or "").strip():
        raise AccountActionError("A reason is required.")
    _check_can_act(actor, target)
    ends = timezone.now() + timedelta(days=int(days)) if days else None
    r = AccountRestriction.objects.create(user=target, kind=kind, reason=reason.strip(), ends_at=ends, created_by=actor)
    if kind in ("suspended", "deactivated"):
        target.is_active = False
        target.save(update_fields=["is_active"])
        _end_sessions(target)
    elif kind == "reverify":
        target.phone_verified = False
        target.email_verified = False
        target.save(update_fields=["phone_verified", "email_verified"])
    until = f" until {timezone.localtime(ends):%d %b %Y}" if ends else ""
    messages = {
        "restricted": "Your ESOKONI account is restricted: you cannot post adverts or send messages",
        "reverify": "Please verify your phone number and email again",
        "suspended": "Your ESOKONI account has been suspended",
        "deactivated": "Your ESOKONI account has been deactivated",
    }
    notify(target, "security", messages[kind] + until + ".",
           f"Reason: {reason.strip()}. If you think this is wrong, you can appeal.", "/support/appeal")
    return r


def lift(actor, target, reason):
    if not (reason or "").strip():
        raise AccountActionError("A reason is required.")
    _check_can_act(actor, target)
    now = timezone.now()
    n = active_restrictions(target).update(lifted_at=now, lifted_by=actor, lift_reason=reason.strip())
    if not target.is_active:
        target.is_active = True
        target.save(update_fields=["is_active"])
    notify(target, "security", "Your ESOKONI account is active again", reason.strip())
    return n


def _end_sessions(user):
    """Sign the user out everywhere (blacklist refresh tokens)."""
    try:
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
        for t in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=t)
    except Exception:
        pass


def lift_expired(now=None):
    """Daily: end suspensions whose time is up and reactivate the account."""
    now = now or timezone.now()
    n = 0
    for r in AccountRestriction.objects.filter(lifted_at__isnull=True, ends_at__lte=now).select_related("user"):
        r.lifted_at = now
        r.lift_reason = "Time limit reached"
        r.save(update_fields=["lifted_at", "lift_reason"])
        u = r.user
        if not u.is_active and not active_restrictions(u).filter(kind__in=["suspended", "deactivated"]).exists():
            u.is_active = True
            u.save(update_fields=["is_active"])
            notify(u, "security", "Your ESOKONI account is active again", "The suspension period has ended.")
        n += 1
    return n
