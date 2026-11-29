"""Provider status callbacks (8.14). Every endpoint checks a secret or a signature first.

  SMS (Africa's Talking):  POST webhooks/sms/africastalking/?token=<COMMS_WEBHOOK_TOKEN>
  E-mail (any service):    POST webhooks/email/?token=<COMMS_WEBHOOK_TOKEN>
                           JSON {"message_id": "...", "event": "delivered|bounced|complaint|opened", "reason": ""}
                           (Brevo's "message-id"/"event" names are understood too)
  WhatsApp (Meta):         GET + POST webhooks/whatsapp/   (verify token + X-Hub-Signature-256)
"""
import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import MessageLog
from .services import consent_service, delivery_service
from .services.sms_service import default_prefix, normalize_phone

log = logging.getLogger("esokoni.communications")
User = get_user_model()
STOP_WORDS = {"stop", "unsubscribe", "stop all", "cancel", "quit"}


def _token_ok(request):
    expected = getattr(settings, "COMMS_WEBHOOK_TOKEN", "")
    given = request.query_params.get("token") or request.headers.get("X-Webhook-Token", "")
    return bool(expected) and hmac.compare_digest(str(given), str(expected))


def _deny():
    return Response({"detail": "Not allowed."}, status=403)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def sms_status(request, provider):
    if not _token_ok(request):
        return _deny()
    data = request.data
    message_id = str(data.get("id") or data.get("messageId") or "")
    if not message_id:
        return Response({"detail": "No message id."}, status=400)
    delivery_service.apply_callback("sms", provider, message_id, data.get("status"),
                                    error=data.get("failureReason") or "",
                                    raw={"networkCode": str(data.get("networkCode", ""))})
    return Response({"ok": True})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def email_status(request):
    if not _token_ok(request):
        return _deny()
    rows = request.data if isinstance(request.data, list) else [request.data]
    for row in rows[:500]:
        if not hasattr(row, "get"):
            continue
        mid = str(row.get("message_id") or row.get("message-id") or row.get("MessageId") or "").strip("<> ")
        event = str(row.get("event") or row.get("status") or "")
        if mid and event:
            delivery_service.apply_callback("email", "email", mid, event, error=str(row.get("reason") or ""))
    return Response({"ok": True})


def _signature_ok(request):
    secret = getattr(settings, "WHATSAPP_APP_SECRET", "")
    sent = request.headers.get("X-Hub-Signature-256", "")
    if not secret or not sent.startswith("sha256="):
        return False
    mine = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sent[7:], mine)


@api_view(["GET", "POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def whatsapp(request):
    if request.method == "GET":  # Meta's one-time subscription check
        p = request.query_params
        expected = getattr(settings, "WHATSAPP_VERIFY_TOKEN", "")
        if p.get("hub.mode") == "subscribe" and expected and hmac.compare_digest(p.get("hub.verify_token", ""), expected):
            return HttpResponse(p.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse("Forbidden", status=403)
    body = request.body  # read before request.data so the signature is checked on the exact bytes
    if not _signature_ok(request):
        return _deny()
    try:
        data = json.loads(body.decode("utf-8"))
    except ValueError:
        return Response({"detail": "Bad JSON."}, status=400)
    for entry in data.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            value = change.get("value") or {}
            for st in value.get("statuses", []) or []:
                errs = st.get("errors") or []
                err = f"{errs[0].get('code')}: {errs[0].get('title')}" if errs else ""
                delivery_service.apply_callback("whatsapp", "meta", st.get("id", ""), st.get("status"), error=err)
            for msg in value.get("messages", []) or []:
                _incoming(msg)
    return Response({"ok": True})


def _incoming(msg):
    """We do not run a chat inbox here; we only honour opt-outs (STOP)."""
    text = str(((msg.get("text") or {}).get("body")) or ((msg.get("button") or {}).get("text")) or "").strip().lower()
    phone = normalize_phone("+" + str(msg.get("from", "")).lstrip("+"), default_prefix())
    MessageLog.objects.create(channel="whatsapp", provider="meta", direction="in", ok=True,
                              status="stop" if text in STOP_WORDS else "message",
                              provider_message_id=str(msg.get("id", ""))[:190], summary={"from": phone[:6] + "..."})
    if text not in STOP_WORDS or not phone:
        return
    local = "0" + phone[4:] if phone.startswith("+256") else phone
    for user in User.objects.filter(phone_number__in=[phone, local, phone[1:]]):
        consent_service.record(user, "whatsapp", "service", False, source="reply_stop", note="Replied STOP")
        consent_service.record(user, "whatsapp", "marketing", False, source="reply_stop", note="Replied STOP")
