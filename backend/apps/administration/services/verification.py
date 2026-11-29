"""Verification of people (individual, dealer, agent). Business verification stays on
the Business record (Stage 4) and is shown in the same staff queue."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.notifications.services import notify

from ..models import SellerVerification

DECISIONS = {
    "under_review": ("under_review", {"pending"}),
    "request_documents": ("needs_documents", {"pending", "under_review"}),
    "approve": ("verified", {"pending", "under_review", "suspended"}),
    "reject": ("rejected", {"pending", "under_review", "needs_documents"}),
    "suspend": ("suspended", {"verified"}),
}
NEEDS_REASON = {"request_documents", "reject", "suspend"}


class VerificationError(Exception):
    pass


def is_identity_verified(user):
    now = timezone.now()
    return SellerVerification.objects.filter(user=user, status="verified").exclude(verified_until__lte=now).exists()


def submit(v):
    if v.status not in ("not_submitted", "rejected", "needs_documents", "expired"):
        raise VerificationError(f"Cannot submit while {v.get_status_display().lower()}.")
    if not v.documents.exists():
        raise VerificationError("Upload at least one document first.")
    v.status = "pending"
    v.submitted_at = timezone.now()
    v.save(update_fields=["status", "submitted_at"])
    return v


def decide(v, actor, action, reason=""):
    if action not in DECISIONS:
        raise VerificationError("action must be one of: " + ", ".join(DECISIONS))
    new, allowed = DECISIONS[action]
    if action in NEEDS_REASON and not (reason or "").strip():
        raise VerificationError("A reason is required.")
    if v.status not in allowed:
        raise VerificationError(f"Cannot {action.replace('_', ' ')} a verification that is {v.get_status_display().lower()}.")
    old = v.status
    v.status = new
    v.decided_by = actor
    v.decided_at = timezone.now()
    v.decision_reason = (reason or "").strip()
    if action == "approve":
        from .platform import get as platform_get
        years = int(platform_get("verification_valid_days", getattr(settings, "ESOKONI_VERIFICATION_VALID_DAYS", 730)))
        v.verified_until = timezone.now() + timedelta(days=years)
    v.save()
    titles = {"under_review": "Your verification is being reviewed", "request_documents": "More documents needed",
              "approve": "You are verified", "reject": "Verification not approved", "suspend": "Verification suspended"}
    notify(v.user, "verification", titles[action], v.decision_reason or "Thank you.", "/account/verification")
    return old


def expire_due(now=None):
    now = now or timezone.now()
    n = 0
    for v in SellerVerification.objects.filter(status="verified", verified_until__lte=now):
        v.status = "expired"
        v.save(update_fields=["status"])
        notify(v.user, "verification", "Your verification has expired", "Please submit current documents to stay verified.",
               "/account/verification")
        n += 1
    return n
