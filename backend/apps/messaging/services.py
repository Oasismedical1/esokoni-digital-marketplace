from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.buyers.models import is_blocked
from apps.notifications.services import notify

from .models import Conversation, Message, MessageAttachment, Participant


class MessagingError(Exception):
    pass


def start_conversation(buyer, listing):
    """Get or create the buyer's conversation about this advert."""
    if listing.seller_id == buyer.id:
        raise MessagingError("You cannot message yourself about your own advert.")
    if is_blocked(buyer, listing.seller):
        raise MessagingError("You cannot message this seller.")
    conv = Conversation.objects.filter(listing=listing, buyer=buyer).first()
    if conv:
        return conv, False
    try:
        with transaction.atomic():
            conv = Conversation.objects.create(listing=listing, business=listing.business, buyer=buyer,
                                               seller=listing.seller, subject=listing.title[:200])
            Participant.objects.create(conversation=conv, user=buyer)
            Participant.objects.create(conversation=conv, user=listing.seller)
    except IntegrityError:  # created at the same moment by another request
        conv = Conversation.objects.get(listing=listing, buyer=buyer)
        return conv, False
    return conv, True


def send_message(conversation, sender, body="", image=None, quiet=False):
    recipient = conversation.seller if sender.id == conversation.buyer_id else conversation.buyer
    from apps.administration.services.accounts import is_restricted
    if is_restricted(sender):
        raise MessagingError("Your account is restricted, so you cannot send messages right now.")
    if is_blocked(sender, recipient):
        raise MessagingError("You cannot message this person.")
    msg = Message.objects.create(conversation=conversation, sender=sender, body=body)
    if image is not None:  # an already-checked ContentFile
        att = MessageAttachment(message=msg)
        att.image.save(image.name, image, save=True)
    now = msg.created_at
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now)
    conversation.last_message_at = now
    Participant.objects.filter(conversation=conversation, user=sender).update(last_read_at=now, archived=False)
    Participant.objects.filter(conversation=conversation, user=recipient).update(archived=False)
    if sender.id != conversation.buyer_id:
        # seller side answered: record the response on any open enquiry (response rate)
        from apps.inquiries.models import Inquiry
        Inquiry.objects.filter(conversation=conversation, responded_at__isnull=True).update(responded_at=now)
        Inquiry.objects.filter(conversation=conversation, status__in=["new", "read"]).update(status="replied")
    if not quiet:
        notify(recipient, "new_message", f"New message from {sender.first_name or 'a user'}",
               (body or "Sent a photo")[:200], f"/messages/{conversation.id}")
    return msg
