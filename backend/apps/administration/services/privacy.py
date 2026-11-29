"""Privacy and retention (Stage 7.12), designed around Uganda's Data Protection and
Privacy Act, 2019: access/export, correction, deletion (anonymisation), retention."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import platform

FINANCIAL_NOTE = ("Invoices, receipts and payment records are kept for financial and legal reasons "
                  "(names on them are removed), as allowed by the law.")


def _dt(v):
    return v.isoformat() if v else None


def export_user_data(user):
    """Everything ESOKONI holds about one person, as plain data."""
    from apps.billing.models import Invoice
    from apps.favourites.models import Favourite, SavedSearch
    from apps.inquiries.models import Inquiry
    from apps.listings.models import Listing
    from apps.messaging.models import Message
    from apps.notifications.models import Notification
    from ..models import ConsentRecord
    p = getattr(user, "esokoni_profile", None)
    return {
        "exported_at": timezone.now().isoformat(),
        "account": {"id": user.id, "email": user.email, "first_name": user.first_name, "last_name": user.last_name,
                    "phone_number": user.phone_number, "account_type": user.account_type,
                    "date_joined": _dt(user.date_joined), "last_login": _dt(user.last_login)},
        "profile": None if p is None else {
            "display_name": p.display_name, "bio": p.bio, "whatsapp_number": p.whatsapp_number,
            "preferred_contact": p.preferred_contact, "district": p.location_district.name if p.location_district_id else p.district,
            "areas_of_operation": p.areas_of_operation},
        "adverts": [{"reference": l.public_reference, "title": l.title, "status": l.status, "price": str(l.price),
                     "created": _dt(l.created_at)} for l in Listing.objects.filter(seller=user)],
        "enquiries_sent": [{"advert": i.listing.public_reference, "message": i.message, "created": _dt(i.created_at)}
                           for i in Inquiry.objects.filter(buyer=user).select_related("listing")],
        "messages_sent": [{"conversation": m.conversation_id, "body": m.body, "sent": _dt(m.created_at)}
                          for m in Message.objects.filter(sender=user)[:5000]],
        "saved_adverts": [f.listing.public_reference for f in Favourite.objects.filter(user=user).select_related("listing")],
        "saved_searches": [{"name": s.name, "filters": s.params} for s in SavedSearch.objects.filter(user=user)],
        "notifications": [{"title": n.title, "created": _dt(n.created_at)} for n in Notification.objects.filter(user=user)[:1000]],
        "invoices": [{"number": i.number, "total": str(i.total), "status": i.status, "issued": _dt(i.issued_at)}
                     for i in Invoice.objects.filter(user=user)],
        "consents": [{"policy": c.policy_kind, "version": c.policy_version, "accepted": c.accepted, "at": _dt(c.created_at)}
                     for c in ConsentRecord.objects.filter(user=user)],
        "communication": _communication(user),
    }


def _communication(user):
    from apps.communications.models import CommunicationConsent, CommunicationPreference, DeviceToken
    return {
        "preferences": [{"category": p.category, "channel": p.channel, "enabled": p.enabled}
                        for p in CommunicationPreference.objects.filter(user=user)],
        "contact_consents": [{"channel": c.channel, "purpose": c.purpose, "granted": c.granted, "source": c.source,
                              "at": _dt(c.created_at)} for c in CommunicationConsent.objects.filter(user=user)],
        "devices": [{"platform": d.platform, "active": d.is_active, "registered": _dt(d.created_at)}
                    for d in DeviceToken.objects.filter(user=user)],
    }


@transaction.atomic
def anonymise_user(user):
    """'Delete my data': removes personal details and content, keeps the minimum the law
    requires (financial records) without names. The account can no longer be used."""
    from apps.buyers.models import RecentlyViewed
    from apps.favourites.models import Favourite, SavedSearch
    from apps.listings.images import delete_files
    from apps.listings.models import Listing
    from apps.messaging.models import Message
    from apps.notifications.models import Notification
    from .accounts import _end_sessions
    for l in Listing.objects.filter(seller=user):
        for ph in l.photos.all():
            delete_files(ph)
            ph.delete()
        for v in l.videos.all():
            if v.file:
                v.file.delete(save=False)
            v.delete()
        l.title = "Removed advert"
        l.description = "This advert was removed at the owner's request."
        l.status = "archived"
        l.location_text = ""
        l.save()
    Message.objects.filter(sender=user).update(body="[deleted]")
    for model in (Favourite, SavedSearch, RecentlyViewed, Notification):
        model.objects.filter(user=user).delete()
    from apps.communications.models import CommunicationPreference, DeviceToken, NotificationEvent, OneTimeCode
    for model in (DeviceToken, CommunicationPreference, OneTimeCode, NotificationEvent):  # consent history is kept
        model.objects.filter(user=user).delete()
    p = getattr(user, "esokoni_profile", None)
    if p is not None:
        if p.avatar:
            p.avatar.delete(save=False)
        p.avatar = None
        p.display_name = p.bio = p.whatsapp_number = p.areas_of_operation = p.district = ""
        p.location_district = p.location_town = p.location_locality = None
        p.save()
    user.email = f"deleted-{user.pk}@deleted.esokoni.invalid"
    user.first_name = "Deleted"
    user.last_name = "user"
    user.phone_number = ""
    user.is_active = False
    user.set_unusable_password()
    user.save()
    _end_sessions(user)


def retention_cleanup(now=None):
    """Delete data we no longer need (run daily). Financial and audit records are kept."""
    from apps.buyers.models import RecentlyViewed
    from apps.notifications.models import Notification
    from ..models import AccountEvent
    now = now or timezone.now()
    n_days = int(platform.get("retention_notifications_days", 180))
    h_days = int(platform.get("retention_history_days", 180))
    notes = Notification.objects.filter(is_read=True, created_at__lt=now - timedelta(days=n_days)).delete()[1].get(
        "notifications.Notification", 0)
    hist = RecentlyViewed.objects.filter(viewed_at__lt=now - timedelta(days=h_days)).delete()[0]
    events = AccountEvent.objects.filter(created_at__lt=now - timedelta(days=365)).delete()[0]
    from apps.communications.models import MessageLog, NotificationEvent, OneTimeCode
    logs = MessageLog.objects.filter(created_at__lt=now - timedelta(days=n_days)).delete()[0]
    NotificationEvent.objects.filter(created_at__lt=now - timedelta(days=n_days), notification__isnull=True).delete()
    OneTimeCode.objects.filter(created_at__lt=now - timedelta(days=7)).delete()
    return {"notifications": notes, "browsing_history": hist, "account_events": events, "message_logs": logs}
