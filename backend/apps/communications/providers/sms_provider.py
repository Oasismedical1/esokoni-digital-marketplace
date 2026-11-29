"""SMS gateways. Only Africa's Talking is built in (widely used in Uganda); add another
class with the same send() and register it in base.get_provider to switch gateway.

.env:  COMMS_SMS_PROVIDER=africastalking
       AT_USERNAME=sandbox        (your Africa's Talking app username; "sandbox" for testing)
       AT_API_KEY=...
       AT_SENDER_ID=              (optional approved sender ID / short code)
Delivery reports: set the callback URL in the Africa's Talking dashboard to
       https://<your-api>/api/v1/communications/webhooks/sms/africastalking/?token=<COMMS_WEBHOOK_TOKEN>
"""
from django.conf import settings

from .base import Provider, Result, http_json

# Africa's Talking per-recipient status codes: 100 Processed, 101 Sent, 102 Queued (accepted);
# 401-409 are permanent problems (risky number, bad sender id, no balance ...); 500-503 are temporary.
ACCEPTED = {100, 101, 102}


class AfricasTalkingProvider(Provider):
    name = "africastalking"
    channel = "sms"

    def __init__(self, sender_id="", options=None):
        self.username = getattr(settings, "AT_USERNAME", "")
        self.api_key = getattr(settings, "AT_API_KEY", "")
        self.sender = sender_id or getattr(settings, "AT_SENDER_ID", "")

    def configured(self):
        return bool(self.username and self.api_key)

    @property
    def url(self):
        host = "api.sandbox.africastalking.com" if self.username == "sandbox" else "api.africastalking.com"
        return f"https://{host}/version1/messaging"

    def send(self, message):
        if not self.configured():
            return Result(ok=False, error="Africa's Talking username/API key missing in .env")
        form = {"username": self.username, "to": message.to, "message": message.text[:459]}
        if self.sender:
            form["from"] = self.sender
        status, body, temporary, err = http_json("POST", self.url, form=form,
                                                 headers={"apiKey": self.api_key})
        if err and not isinstance(body, dict):
            return Result(ok=False, temporary=temporary, error=err, http_status=status)
        recipients = ((body or {}).get("SMSMessageData") or {}).get("Recipients") or [] if isinstance(body, dict) else []
        if not recipients:
            text = ((body or {}).get("SMSMessageData") or {}).get("Message", "") if isinstance(body, dict) else str(body)
            return Result(ok=False, temporary=temporary, error=(err or text or "no recipient in reply")[:200],
                          http_status=status)
        r = recipients[0]
        code = int(r.get("statusCode") or 0)
        summary = {"status": r.get("status"), "statusCode": code, "cost": r.get("cost")}
        if code in ACCEPTED:
            return Result(ok=True, message_id=str(r.get("messageId") or ""), status=str(r.get("status") or "sent"),
                          http_status=status, summary=summary)
        return Result(ok=False, temporary=code >= 500, error=f"{r.get('status')} ({code})"[:200], http_status=status,
                      summary=summary)
