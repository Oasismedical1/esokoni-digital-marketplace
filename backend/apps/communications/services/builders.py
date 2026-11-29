"""Builds the provider message for one delivery, using the channel services."""
from . import email_service, push_service, sms_service, template_service, whatsapp_service

BUILDERS = {"email": email_service.build, "sms": sms_service.build, "whatsapp": whatsapp_service.build,
            "push": push_service.build}


def context_for(d):
    ctx = dict(d.event.payload or {})
    user = d.user
    ctx.setdefault("first_name", user.first_name or "")
    ctx.setdefault("minutes", 10)
    ctx["site"] = template_service.site_url()
    ctx["url"] = template_service.absolute(ctx.get("link"))
    ctx["essential"] = d.notification_id is None or ctx.get("kind") in ("security", "welcome", "account")
    return ctx


def build(d):
    """-> (Message or None, masked destination, problem text)"""
    if d.event.payload.get("code") == "***":
        return None, "", "One-time code already used up"
    builder = BUILDERS.get(d.channel)
    if builder is None:
        return None, "", f"No builder for {d.channel}"
    return builder(d, context_for(d))
