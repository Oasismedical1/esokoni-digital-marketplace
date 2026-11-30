"""Online orders (Stage 8D).

An order is a request: the buyer pays the seller on pickup or delivery. ESOKONI never holds the
money. Every step is posted into the buyer-seller conversation as an order card, and the other
side gets a notification (in-app, plus e-mail/WhatsApp/push as they chose).
"""
import re
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone

from apps.listings.models import Listing
from apps.notifications.services import notify

from .models import Order, OrderEvent, OrderSettings, SellerReview

ORDERABLE_TYPES = ("sale",)
NO_PRICE_TYPES = ("on_request", "contact")


class OrderError(Exception):
    pass


def _setting(name, default):
    return getattr(settings, name, default)


def money(amount, currency="UGX"):
    if amount is None:
        return "price to be agreed"
    return f"{currency} {amount:,.0f}"


# ---------------------------------------------------------------- who may do what

def managed_ids(user):
    from apps.listings.views import managed_business_ids
    return managed_business_ids(user)


def can_manage(user, seller_id, business_id):
    if not user or not user.is_authenticated:
        return False
    return user.id == seller_id or bool(business_id and business_id in managed_ids(user))


def is_seller_side(order, user):
    return can_manage(user, order.seller_id, order.business_id)


def is_buyer(order, user):
    return bool(user and user.is_authenticated and order.buyer_id == user.id)


# ---------------------------------------------------------------- settings per advert

# Words in a category name that mean "no online orders": property, vehicles, jobs, services, rentals.
NO_ORDER_WORDS = {
    "property", "properties", "real", "estate", "land", "lands", "plot", "plots", "house", "houses", "housing",
    "apartment", "apartments", "rental", "rentals", "rent", "vehicle", "vehicles", "car", "cars", "motorcycle",
    "motorcycles", "motorbike", "motorbikes", "boda", "truck", "trucks", "lorry", "lorries", "tractor", "tractors",
    "job", "jobs", "vacancy", "vacancies", "service", "services",
}


def _words(text):
    return set(re.findall(r"[a-z]+", (text or "").lower()))


def category_allows_orders(category):
    """False for property, land, vehicles, jobs, services and rentals (the category or any parent)."""
    stop = set(_setting("ESOKONI_NO_ORDER_WORDS", NO_ORDER_WORDS))
    seen = 0
    while category is not None and seen < 6:
        if (_words(category.name) | _words(category.slug.replace("-", " "))) & stop:
            return False
        category = category.parent
        seen += 1
    return True


def orderable(listing):
    """Items for sale in goods categories can take online orders."""
    return listing.listing_type in ORDERABLE_TYPES and category_allows_orders(listing.category)


def settings_for(listing):
    """The seller's saved choice, or the default: ON (pickup) for goods, OFF for everything else."""
    saved = OrderSettings.objects.filter(listing=listing).first()
    if saved:
        return saved
    return OrderSettings(listing=listing, accepts_orders=bool(_setting("ESOKONI_ORDERS_DEFAULT_ON", True)) and orderable(listing),
                         pickup=True, delivery=False)


def public_settings(listing):
    """What the advert page needs to show "Order now", or None when the advert takes no orders."""
    try:
        s = listing.order_settings
    except OrderSettings.DoesNotExist:
        s = settings_for(listing)
    if not (s.accepts_orders and orderable(listing) and listing.quantity > 0
            and listing.is_live and (s.pickup or s.delivery)):
        return None
    return {
        "pickup": s.pickup,
        "delivery": s.delivery,
        "delivery_fee": None if s.delivery_fee is None else str(s.delivery_fee),
        "delivery_areas": s.delivery_areas,
        "max_quantity": max(1, min(s.max_per_order, listing.quantity)),
        "in_stock": listing.quantity,
        "price_agreed_later": listing.price_type in NO_PRICE_TYPES,
    }


# ---------------------------------------------------------------- placing an order

def _clean_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if not 9 <= len(digits) <= 15:
        raise OrderError("Enter a phone number the seller can call.")
    return ("+" if str(raw).strip().startswith("+") else "") + digits


def _summary_lines(order):
    lines = [f"{order.quantity} x {order.title}"]
    if order.fulfilment == "delivery":
        where = ", ".join(p for p in [order.address, order.district.name if order.district else ""] if p)
        fee = "" if order.delivery_fee is None else (" (free delivery)" if order.delivery_fee == 0
                                                     else f" (delivery {money(order.delivery_fee, order.currency)})")
        lines.append(f"Delivery to {where}{fee}")
    else:
        lines.append("Pickup from the seller")
    lines.append(f"Total: {money(order.total, order.currency)} - paid to the seller on "
                 f"{'delivery' if order.fulfilment == 'delivery' else 'pickup'}")
    return lines


def place_order(buyer, listing, *, quantity, fulfilment, phone, district=None, address="", note=""):
    from apps.administration.services.accounts import is_restricted
    from apps.buyers.models import is_blocked
    from apps.messaging import services as chat

    if listing.seller_id == buyer.id or can_manage(buyer, listing.seller_id, listing.business_id):
        raise OrderError("You cannot order from your own advert.")
    if is_restricted(buyer):
        raise OrderError("Your account is restricted, so you cannot place orders right now.")
    if is_blocked(buyer, listing.seller):
        raise OrderError("You cannot order from this seller.")
    opts = public_settings(listing)
    if not opts:
        raise OrderError("This advert does not take online orders. Contact the seller instead.")
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise OrderError("Choose how many you want.")
    if not 1 <= quantity <= opts["max_quantity"]:
        raise OrderError(f"You can order between 1 and {opts['max_quantity']}.")
    if fulfilment not in ("pickup", "delivery") or not opts[fulfilment]:
        raise OrderError("Choose pickup or delivery as offered by the seller.")
    address = str(address or "").strip()[:255]
    if fulfilment == "delivery" and (district is None or len(address) < 4):
        raise OrderError("Give your district and a delivery address (area, street or landmark).")
    phone = _clean_phone(phone)
    note = str(note or "").strip()[:1000]

    now = timezone.now()
    if Order.objects.filter(buyer=buyer, created_at__gte=now - timedelta(days=1)).count() >= _setting("ESOKONI_ORDERS_PER_DAY", 10):
        raise OrderError("You have placed many orders today. Please try again tomorrow.")
    open_one = Order.objects.filter(buyer=buyer, listing=listing, status__in=Order.OPEN).first()
    if open_one:
        raise OrderError(f"You already have an open order for this advert ({open_one.reference}).")

    try:
        conv, _ = chat.start_conversation(buyer, listing)
    except chat.MessagingError as exc:
        raise OrderError(str(exc))

    s = settings_for(listing)
    with transaction.atomic():
        order = Order.objects.create(
            listing=listing, business=listing.business, buyer=buyer, seller=listing.seller, conversation=conv,
            title=listing.title[:180], currency=listing.currency or "UGX", quantity=quantity, fulfilment=fulfilment,
            unit_price=None if listing.price_type in NO_PRICE_TYPES else listing.price,
            delivery_fee=s.delivery_fee if fulfilment == "delivery" else None,
            district=district, address=address if fulfilment == "delivery" else "", phone=phone, note=note)
        body = "\n".join([f"New order {order.reference}"] + _summary_lines(order) + ([f"Note: {note}"] if note else []))
        _post(order, buyer, "placed", body)
    notify(listing.seller, "new_order", f"New order {order.reference}",
           f"{quantity} x {order.title} from {buyer.first_name or 'a buyer'}. Accept or decline it in ESOKONI.",
           f"/dashboard/orders/{order.reference}", dedupe_key=f"order:{order.reference}:placed",
           context={"order": order.reference, "title": order.title, "quantity": quantity})
    return order


# ---------------------------------------------------------------- steps

def _post(order, actor, kind, body, note=""):
    """Record the step and put the order card into the chat (when the chat still allows it)."""
    from apps.messaging import services as chat
    msg = None
    if order.conversation_id and actor is not None:
        try:
            msg = chat.send_message(order.conversation, actor, body, quiet=True)
        except chat.MessagingError:
            msg = None
    return OrderEvent.objects.create(order=order, kind=kind, actor=actor, note=note[:255], message=msg)


def _tell(user, order, title, body, step):
    link = f"/dashboard/orders/{order.reference}"
    notify(user, "order_update", title, body, link, dedupe_key=f"order:{order.reference}:{step}",
           context={"order": order.reference, "title": order.title})


def _lock(order, statuses, message):
    o = Order.objects.select_for_update().get(pk=order.pk)
    if o.status not in statuses:
        raise OrderError(message)
    return o


def _restore_stock(o, now):
    if not (o.stock_taken and o.listing_id):
        return
    listing = Listing.objects.select_for_update().get(pk=o.listing_id)
    listing.quantity += o.quantity
    fields = ["quantity", "updated_at"]
    if listing.status == "sold" and (listing.expires_at is None or listing.expires_at > now):
        listing.status, listing.sold_at = "published", None
        fields += ["status", "sold_at"]
    listing.save(update_fields=fields)
    o.stock_taken = False


def accept(order, user):
    if not is_seller_side(order, user):
        raise OrderError("Only the seller can accept this order.")
    now = timezone.now()
    with transaction.atomic():
        o = _lock(order, ("new",), "This order can no longer be accepted.")
        if o.listing_id:
            listing = Listing.objects.select_for_update().get(pk=o.listing_id)
            if listing.quantity < o.quantity:
                raise OrderError(f"Only {listing.quantity} left in stock. Update the stock or decline the order.")
            listing.quantity -= o.quantity
            fields = ["quantity", "updated_at"]
            if listing.quantity == 0 and listing.status == "published":
                listing.status, listing.sold_at = "sold", now
                fields += ["status", "sold_at"]
            listing.save(update_fields=fields)
            o.stock_taken = True
        o.status, o.accepted_at = "accepted", now
        o.save()
        how = "delivery" if o.fulfilment == "delivery" else "pickup"
        _post(o, user, "accepted", f"Order {o.reference} accepted.\nPay the seller on {how}. "
                                   "You will be told when it is ready.")
    _tell(o.buyer, o, f"Order {o.reference} accepted", f"The seller accepted your order for {o.title}.", "accepted")
    return o


def decline(order, user, reason):
    if not is_seller_side(order, user):
        raise OrderError("Only the seller can decline this order.")
    reason = str(reason or "").strip()
    if len(reason) < 3:
        raise OrderError("Tell the buyer why (e.g. out of stock).")
    now = timezone.now()
    with transaction.atomic():
        o = _lock(order, ("new", "accepted", "ready"), "This order can no longer be declined.")
        _restore_stock(o, now)
        o.status, o.decline_reason, o.closed_at = "declined", reason[:255], now
        o.save()
        _post(o, user, "declined", f"Order {o.reference} declined.\nReason: {reason[:255]}", reason)
    _tell(o.buyer, o, f"Order {o.reference} declined", f"Reason: {reason[:200]}", "declined")
    return o


def mark_ready(order, user):
    if not is_seller_side(order, user):
        raise OrderError("Only the seller can do that.")
    with transaction.atomic():
        o = _lock(order, ("accepted",), "Accept the order first.")
        o.status, o.ready_at = "ready", timezone.now()
        o.save()
        text = ("is on the way" if o.fulfilment == "delivery" else "is ready for pickup")
        _post(o, user, "ready", f"Order {o.reference} {text}.")
    _tell(o.buyer, o, f"Order {o.reference} {text}", o.title, "ready")
    return o


def mark_delivered(order, user):
    if not is_seller_side(order, user):
        raise OrderError("Only the seller can do that.")
    with transaction.atomic():
        o = _lock(order, ("accepted", "ready"), "This order cannot be marked as handed over now.")
        o.status, o.delivered_at = "delivered", timezone.now()
        o.save()
        _post(o, user, "delivered", f"Order {o.reference} handed over.\nPlease confirm you received it.")
    _tell(o.buyer, o, f"Did you receive order {o.reference}?",
          "The seller says it was handed over. Confirm and rate the seller.", "delivered")
    return o


def complete(order, user):
    if not is_buyer(order, user):
        raise OrderError("Only the buyer can confirm receiving the order.")
    with transaction.atomic():
        o = _lock(order, ("accepted", "ready", "delivered"), "This order is not open.")
        o.status, o.completed_at = "completed", timezone.now()
        o.save()
        _post(o, user, "completed", f"Order {o.reference} received. Thank you!")
    _tell(o.seller, o, f"Order {o.reference} received", f"The buyer confirmed receiving {o.title}.", "completed")
    return o


def cancel(order, user, reason=""):
    if not is_buyer(order, user):
        raise OrderError("Only the buyer can cancel this order.")
    reason = str(reason or "").strip()[:255]
    now = timezone.now()
    with transaction.atomic():
        o = _lock(order, ("new", "accepted", "ready"), "This order can no longer be cancelled.")
        _restore_stock(o, now)
        o.status, o.cancel_reason, o.closed_at = "cancelled", reason, now
        o.save()
        _post(o, user, "cancelled", f"Order {o.reference} cancelled by the buyer." + (f"\nReason: {reason}" if reason else ""), reason)
    _tell(o.seller, o, f"Order {o.reference} cancelled", reason or o.title, "cancelled")
    return o


def review(order, user, rating, comment=""):
    if not is_buyer(order, user):
        raise OrderError("Only the buyer can rate this order.")
    if order.status != "completed":
        raise OrderError("You can rate the seller after you confirm receiving the order.")
    if SellerReview.objects.filter(order=order).exists():
        raise OrderError("You have already rated this order.")
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        rating = 0
    if not 1 <= rating <= 5:
        raise OrderError("Choose 1 to 5 stars.")
    r = SellerReview.objects.create(order=order, seller=order.seller, buyer=user, rating=rating,
                                    comment=str(comment or "").strip()[:500])
    _tell(order.seller, order, f"New {rating}-star rating", r.comment[:200] or order.title, "review")
    return r


def allowed_actions(order, user):
    out = []
    if is_seller_side(order, user):
        out += {"new": ["accept", "decline"], "accepted": ["ready", "delivered", "decline"],
                "ready": ["delivered", "decline"]}.get(order.status, [])
    if is_buyer(order, user):
        out += {"new": ["cancel"], "accepted": ["complete", "cancel"], "ready": ["complete", "cancel"],
                "delivered": ["complete"]}.get(order.status, [])
        if order.status == "completed" and not SellerReview.objects.filter(order=order).exists():
            out.append("review")
    return out


# ---------------------------------------------------------------- ratings and the daily job

def rating_for(user):
    agg = SellerReview.objects.filter(seller=user, is_hidden=False).aggregate(avg=Avg("rating"), n=Count("id"))
    if not agg["n"]:
        return None
    return {"average": round(float(agg["avg"]), 1), "count": agg["n"]}


def summary(user):
    mine = managed_ids(user)
    seller_q = Q(seller=user) | Q(business_id__in=mine)
    return {
        "buyer_open": Order.objects.filter(buyer=user, status__in=Order.OPEN).count(),
        "seller_new": Order.objects.filter(seller_q, status="new").count(),
        "seller_open": Order.objects.filter(seller_q, status__in=Order.OPEN).count(),
    }


def daily(now=None):
    """Close orders the seller never answered and confirm old handed-over orders."""
    now = now or timezone.now()
    cancelled = completed = 0
    for o in Order.objects.filter(status="new", created_at__lt=now - timedelta(days=_setting("ESOKONI_ORDER_AUTO_CANCEL_DAYS", 3))):
        with transaction.atomic():
            o = Order.objects.select_for_update().get(pk=o.pk)
            if o.status != "new":
                continue
            o.status, o.cancel_reason, o.closed_at = "cancelled", "The seller did not answer in time.", now
            o.save()
            OrderEvent.objects.create(order=o, kind="expired", note="No answer from the seller")
        _tell(o.buyer, o, f"Order {o.reference} closed", "The seller did not answer in time. Try another seller.", "expired")
        _tell(o.seller, o, f"Order {o.reference} closed", "You did not answer in time, so the order was closed.", "expired-seller")
        cancelled += 1
    for o in Order.objects.filter(status="delivered", delivered_at__lt=now - timedelta(days=_setting("ESOKONI_ORDER_AUTO_COMPLETE_DAYS", 7))):
        Order.objects.filter(pk=o.pk, status="delivered").update(status="completed", completed_at=now, updated_at=now)
        OrderEvent.objects.create(order=o, kind="completed", note="Confirmed automatically after the handover")
        completed += 1
    return {"cancelled": cancelled, "completed": completed}
