"""Push messages (8.10) with a deep link the app opens after sign-in checks."""
from ..models import DeviceToken
from ..providers.base import Message
from . import template_service


def build(d, ctx):
    tokens = list(DeviceToken.objects.filter(user=d.user, is_active=True).values_list("token", flat=True)[:20])
    if not tokens:
        return None, "", "No registered device"
    words = template_service.render(d.event.event_type, "push", ctx)
    data = {"link": ctx.get("link", ""), "kind": ctx.get("kind", d.event.event_type),
            "notification_id": d.notification_id or ""}
    return (Message(channel="push", to=tokens, subject=words["subject"], text=words["text"], data=data),
            f"{len(tokens)} device(s)", "")
