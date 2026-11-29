"""WhatsApp Business Platform - Meta Cloud API (the official API; other approved providers
such as 360dialog use the same message format).

.env:  COMMS_WHATSAPP_PROVIDER=meta
       WHATSAPP_TOKEN=...              (permanent system-user access token)
       WHATSAPP_PHONE_NUMBER_ID=...
       WHATSAPP_APP_SECRET=...         (checks the signature on incoming webhooks)
       WHATSAPP_VERIFY_TOKEN=...       (any secret word; also typed into the Meta dashboard)
       WHATSAPP_API_VERSION=v21.0
Business-started messages must use templates approved by Meta. Set the template names in
Django admin > Message templates (channel WhatsApp) or the default in Provider configuration.
"""
from django.conf import settings

from .base import Provider, Result, http_json


class MetaCloudProvider(Provider):
    name = "meta"
    channel = "whatsapp"

    def __init__(self, sender_id="", options=None):
        self.token = getattr(settings, "WHATSAPP_TOKEN", "")
        self.phone_id = sender_id or getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
        self.version = getattr(settings, "WHATSAPP_API_VERSION", "v21.0")
        self.options = options or {}

    def configured(self):
        return bool(self.token and self.phone_id)

    def send(self, message):
        if not self.configured():
            return Result(ok=False, error="WhatsApp token/phone number id missing in .env")
        tpl = message.data.get("template")
        if not tpl:
            return Result(ok=False, error="No approved WhatsApp template for this message")
        params = [{"type": "text", "text": str(p)[:1000] or "-"} for p in message.data.get("params", [])]
        payload = {
            "messaging_product": "whatsapp", "to": str(message.to).lstrip("+"), "type": "template",
            "template": {"name": tpl, "language": {"code": message.data.get("language") or "en"},
                         "components": [{"type": "body", "parameters": params}] if params else []},
        }
        url = f"https://graph.facebook.com/{self.version}/{self.phone_id}/messages"
        status, body, temporary, err = http_json("POST", url, payload=payload,
                                                 headers={"Authorization": f"Bearer {self.token}"})
        if isinstance(body, dict) and body.get("messages"):
            return Result(ok=True, message_id=str(body["messages"][0].get("id", "")), status="accepted",
                          http_status=status)
        detail = ""
        if isinstance(body, dict) and body.get("error"):
            e = body["error"]
            detail = f"{e.get('code')}: {e.get('message')}"
            # 130429 = rate limit, 131000/131016 = temporary service problems
            temporary = temporary or e.get("code") in (4, 80007, 130429, 131000, 131016)
        return Result(ok=False, temporary=temporary, error=(detail or err or "WhatsApp error")[:200], http_status=status)
