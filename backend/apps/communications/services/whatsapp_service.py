"""WhatsApp messages (8.7): approved templates only, never marketing without consent."""
from ..providers.base import Message, mask
from . import template_service
from .sms_service import default_prefix, normalize_phone


def build(d, ctx):
    phone = normalize_phone(ctx.get("to") or d.user.phone_number, default_prefix())
    if not phone:
        return None, "", "No valid phone number"
    words = template_service.render(d.event.event_type, "whatsapp", ctx)
    if not words.get("template"):
        return None, mask(phone), "No approved WhatsApp template set for this message"
    return (Message(channel="whatsapp", to=phone, text=words["text"],
                    data={"template": words["template"], "params": words["params"], "language": words["language"]}),
            mask(phone), "")
