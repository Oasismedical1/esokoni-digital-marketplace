"""E-mail messages (8.9): responsive HTML with a plain-text part."""
from ..providers.base import Message, mask
from . import template_service


def build(d, ctx):
    to = ctx.get("to") or d.user.email
    if not to:
        return None, "", "No e-mail address"
    words = template_service.render(d.event.event_type, "email", ctx)
    return (Message(channel="email", to=to, subject=words["subject"], text=words["text"], html=words["html"]),
            mask(to), "")
