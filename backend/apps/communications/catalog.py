"""What can be sent, grouped into categories the user controls (Stage 8.12)."""

# category: (label, {channel: (on_by_default, locked)}) - a channel missing from the dict is not offered
# "locked" = essential service/security message; the user cannot switch it off.
CATEGORIES = {
    "account_security": ("Account & security", {
        "in_app": (True, True), "email": (True, True), "sms": (False, False), "push": (True, False)}),
    "payments": ("Payments & subscriptions", {
        "in_app": (True, True), "email": (True, True), "sms": (False, False), "whatsapp": (True, False),
        "push": (True, False)}),
    "enquiries": ("New enquiries", {
        "in_app": (True, True), "email": (True, False), "sms": (False, False), "whatsapp": (True, False),
        "push": (True, False)}),
    "orders": ("Orders", {
        "in_app": (True, True), "email": (True, False), "sms": (False, False), "whatsapp": (True, False),
        "push": (True, False)}),
    "messages": ("Messages", {
        "in_app": (True, True), "email": (False, False), "sms": (False, False), "whatsapp": (False, False),
        "push": (True, False)}),
    "adverts": ("My advertisements", {
        "in_app": (True, True), "email": (True, False), "whatsapp": (True, False), "push": (True, False)}),
    "saved_searches": ("Saved searches", {
        "in_app": (True, True), "email": (True, False), "push": (True, False)}),
    "saved_ads": ("Saved advertisements", {
        "in_app": (True, True), "email": (False, False), "push": (True, False)}),
    "business": ("Business & verification", {
        "in_app": (True, True), "email": (True, False), "sms": (False, False), "whatsapp": (True, False),
        "push": (True, False)}),
    "support": ("Complaints & reports", {
        "in_app": (True, True), "email": (True, False), "whatsapp": (True, False), "push": (True, False)}),
    "staff": ("Staff alerts", {"in_app": (True, True), "email": (True, False), "push": (True, False)}),
    "general": ("Other notices", {"in_app": (True, True), "email": (False, False), "push": (True, False)}),
    "marketing": ("Offers & news", {
        "in_app": (False, False), "email": (False, False), "sms": (False, False), "whatsapp": (False, False),
        "push": (False, False)}),
}

KIND_CATEGORY = {
    "welcome": "account_security", "account": "account_security", "security": "account_security",
    "payment_confirmed": "payments", "payment_pending": "payments", "payment_failed": "payments",
    "payment_reversed": "payments", "refund": "payments", "invoice_issued": "payments",
    "subscription_activated": "payments", "subscription_renewal": "payments", "subscription_expired": "payments",
    "promotion_activated": "payments", "promotion_completed": "payments", "promotion_ending": "adverts",
    "new_inquiry": "enquiries",
    "new_order": "orders", "order_update": "orders",
    "new_message": "messages", "inquiry_reply": "messages",
    "listing_submitted": "adverts", "listing_approved": "adverts", "listing_rejected": "adverts",
    "listing_suspended": "adverts", "listing_expiring": "adverts", "listing_expired": "adverts", "moderation": "adverts",
    "saved_search_match": "saved_searches", "saved_ad_update": "saved_ads",
    "business": "business", "verification": "business",
    "report_update": "support", "support": "support",
    "staff_alert": "staff", "marketing": "marketing", "general": "general",
}

# kinds whose text must never go to WhatsApp/SMS/push previews in full (they may hold codes)
SENSITIVE_KEYS = ("code", "to", "reset_url", "verify_url")

# menu filters in the notification centre (8.17): menu name -> categories
MENU_FILTERS = {
    "adverts": ["adverts", "saved_ads", "saved_searches"],
    "messages": ["messages", "enquiries", "orders"],
    "payments": ["payments"],
    "account_security": ["account_security"],
    "business": ["business"],
    "support": ["support"],
}


def category_of(kind):
    return KIND_CATEGORY.get(kind, "general")


def kinds_in(categories):
    cats = set(categories)
    return [k for k, c in KIND_CATEGORY.items() if c in cats]


def default_for(category, channel):
    """(available, on_by_default, locked)"""
    spec = CATEGORIES.get(category, CATEGORIES["general"])[1]
    if channel not in spec:
        return False, False, False
    on, locked = spec[channel]
    return True, on, locked
