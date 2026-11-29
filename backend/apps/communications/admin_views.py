"""Communication management for staff (8.17): delivery logs, failed messages, provider
status and configuration, templates, consent records and delivery analytics."""
from datetime import timedelta

from django.conf import settings
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.administration.services import audit
from apps.administration.views.common import bad, paginate

from .models import (CommunicationConsent, MessageLog, MessageTemplate, NotificationDelivery,
                     ProviderConfiguration)
from .permissions import CanManage, CanView
from .providers.base import get_provider
from .selectors import provider_stats
from .serializers import (ConsentSerializer, DeliverySerializer, MessageLogSerializer, ProviderConfigSerializer,
                          TemplateSerializer)
from .services import delivery_service, template_service

CHANNELS = ("email", "sms", "whatsapp", "push")


def _deliveries(params):
    qs = NotificationDelivery.objects.select_related("event", "user", "notification")
    for key in ("channel", "status", "provider"):
        if params.get(key):
            qs = qs.filter(**{key: params[key]})
    if str(params.get("user", "")).isdigit():
        qs = qs.filter(user_id=int(params["user"]))
    if params.get("event"):
        qs = qs.filter(event__event_type=params["event"])
    if params.get("q"):
        q = params["q"]
        qs = qs.filter(Q(provider_message_id__icontains=q) | Q(user__email__iexact=q) | Q(last_error__icontains=q))
    return qs.order_by("-created_at", "-id")


@api_view(["GET"])
@permission_classes([CanView])
def delivery_logs(request):
    """?channel&status&provider&user=<id>&event=<kind>&q=<message id / e-mail / error>"""
    return paginate(request, _deliveries(request.query_params), DeliverySerializer)


@api_view(["GET"])
@permission_classes([CanView])
def delivery_detail(request, pk):
    d = get_object_or_404(NotificationDelivery.objects.select_related("event", "user"), pk=pk)
    return Response({"delivery": DeliverySerializer(d).data,
                     "history": MessageLogSerializer(d.logs.all()[:50], many=True).data})


@api_view(["GET"])
@permission_classes([CanView])
def failed_deliveries(request):
    qs = _deliveries(request.query_params).filter(status__in=("failed", "retrying"))
    return paginate(request, qs, DeliverySerializer)


@api_view(["POST"])
@permission_classes([CanManage])
def retry_delivery(request, pk):
    d = get_object_or_404(NotificationDelivery, pk=pk)
    try:
        delivery_service.retry(d)
    except ValueError as exc:
        return bad(exc)
    audit.record(request, "communications.retry", ("delivery", d.pk, f"{d.channel} to user {d.user_id}"))
    return Response(DeliverySerializer(d).data)


@api_view(["POST"])
@permission_classes([CanManage])
def cancel_delivery(request, pk):
    d = get_object_or_404(NotificationDelivery, pk=pk)
    if d.status not in ("pending", "retrying"):
        return bad("Only waiting messages can be cancelled.")
    d.status, d.last_error = "cancelled", f"Cancelled by staff: {request.data.get('reason', '')}"[:255]
    d.save(update_fields=["status", "last_error", "updated_at"])
    audit.record(request, "communications.cancel", ("delivery", d.pk, d.channel), reason=str(request.data.get("reason", "")))
    return Response(DeliverySerializer(d).data)


@api_view(["GET"])
@permission_classes([CanView])
def provider_status(request):
    out = []
    for ch in CHANNELS:
        cfg = ProviderConfiguration.objects.filter(channel=ch).first()
        p = get_provider(ch)
        out.append({
            "channel": ch,
            "provider": p.name if p else "off",
            "switched_on": p is not None,
            "credentials_present": bool(p and p.configured()),
            "live_ready": bool(p and p.configured() and p.name != "console"),
            "sender_id": cfg.sender_id if cfg else "",
            **provider_stats(ch),
        })
    return Response({"channels": out, "delivery_mode": delivery_service.delivery_mode(),
                     "webhook_token_set": bool(getattr(settings, "COMMS_WEBHOOK_TOKEN", "")),
                     "note": "'sent' = accepted by the provider. Only provider callbacks mark messages delivered."})


@api_view(["GET", "PATCH"])
@permission_classes([CanManage])
def provider_config(request, channel):
    if channel not in CHANNELS:
        return bad("Unknown channel.", 404)
    cfg, _ = ProviderConfiguration.objects.get_or_create(channel=channel)
    if request.method == "PATCH":
        before = ProviderConfigSerializer(cfg).data
        ser = ProviderConfigSerializer(cfg, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save(updated_by=request.user)
        audit.record(request, "communications.provider_changed", ("provider", channel, channel), before=before,
                     after=ser.data, reason=str(request.data.get("reason", "")))
    return Response(ProviderConfigSerializer(cfg).data)


@api_view(["GET", "POST"])
@permission_classes([CanManage])
def templates(request):
    if request.method == "POST":
        ser = TemplateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        t = ser.save(updated_by=request.user)
        audit.record(request, "communications.template_created", ("template", t.pk, str(t)), after=ser.data)
        return Response(ser.data, status=201)
    qs = MessageTemplate.objects.all()
    for key in ("event", "channel"):
        if request.query_params.get(key):
            qs = qs.filter(**{key: request.query_params[key]})
    return Response(TemplateSerializer(qs, many=True).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([CanManage])
def template_detail(request, pk):
    t = get_object_or_404(MessageTemplate, pk=pk)
    before = TemplateSerializer(t).data
    if request.method == "DELETE":
        t.delete()
        audit.record(request, "communications.template_deleted", ("template", pk, before["event"]), before=before)
        return Response(status=204)
    ser = TemplateSerializer(t, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save(updated_by=request.user)
    audit.record(request, "communications.template_changed", ("template", t.pk, str(t)), before=before, after=ser.data)
    return Response(ser.data)


@api_view(["POST"])
@permission_classes([CanManage])
def template_preview(request):
    """{"event": "new_inquiry", "channel": "email", "context": {"title": "...", "body": "..."}}"""
    channel = request.data.get("channel", "email")
    if channel not in CHANNELS:
        return bad("Unknown channel.")
    ctx = {"title": "New enquiry about Toyota Premio 2015", "body": "Is it still available?", "link": "/inquiries/1",
           "first_name": "Akello", "code": "123456", "minutes": 10}
    if isinstance(request.data.get("context"), dict):
        ctx.update(request.data["context"])
    return Response(template_service.render(request.data.get("event", "general"), channel, ctx))


@api_view(["GET"])
@permission_classes([CanView])
def consent_records(request):
    qs = CommunicationConsent.objects.select_related("user")
    if str(request.query_params.get("user", "")).isdigit():
        qs = qs.filter(user_id=int(request.query_params["user"]))
    for key in ("channel", "purpose"):
        if request.query_params.get(key):
            qs = qs.filter(**{key: request.query_params[key]})
    return paginate(request, qs, ConsentSerializer)


@api_view(["GET"])
@permission_classes([CanView])
def message_logs(request):
    qs = MessageLog.objects.all()
    for key in ("channel", "provider", "direction"):
        if request.query_params.get(key):
            qs = qs.filter(**{key: request.query_params[key]})
    return paginate(request, qs, MessageLogSerializer)


@api_view(["GET"])
@permission_classes([CanView])
def analytics(request):
    """?days=30 - volumes, success rate and time to delivery per channel."""
    try:
        days = max(1, min(365, int(request.query_params.get("days", 30))))
    except ValueError:
        days = 30
    since = timezone.now() - timedelta(days=days)
    qs = NotificationDelivery.objects.filter(created_at__gte=since)
    out = []
    for ch in CHANNELS:
        c = qs.filter(channel=ch)
        counts = dict(c.values_list("status").annotate(n=Count("id")))
        total = sum(counts.values())
        ok = sum(counts.get(s, 0) for s in ("sent", "delivered", "read"))
        confirmed = sum(counts.get(s, 0) for s in ("delivered", "read"))
        lag = (c.filter(delivered_at__isnull=False, sent_at__isnull=False)
               .annotate(lag=ExpressionWrapper(F("delivered_at") - F("sent_at"), output_field=DurationField()))
               .aggregate(a=Avg("lag"))["a"])
        out.append({"channel": ch, "total": total, "by_status": counts,
                    "accepted_rate": round(100 * ok / total, 1) if total else None,
                    "confirmed_delivered_rate": round(100 * confirmed / total, 1) if total else None,
                    "avg_seconds_to_deliver": round(lag.total_seconds(), 1) if lag else None})
    top_errors = list(qs.filter(status="failed").values("channel", "last_error").annotate(n=Count("id"))
                      .order_by("-n")[:10])
    return Response({"days": days, "channels": out, "top_errors": top_errors})
