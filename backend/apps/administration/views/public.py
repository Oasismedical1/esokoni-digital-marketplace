"""Public and user-facing Stage 7B endpoints: platform info, policies, privacy."""
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.core.throttles import ReportThrottle

from ..models import ConsentRecord, DataRequest, PolicyDocument
from ..services import platform, privacy
from ..services.audit import client_ip
from .common import bad


@api_view(["GET"])
@permission_classes([AllowAny])
def platform_info(request):
    """Public settings for the website/app: name, contacts, currency, maintenance, current policies."""
    data = {k: v["value"] for k, v in platform.all_settings(public_only=True).items()}
    data["policies"] = {d.kind: {"version": d.version, "title": d.title, "published_at": d.published_at}
                        for d in PolicyDocument.objects.filter(is_current=True)}
    from apps.locations.models import Country
    data["countries"] = [{"code": c.code, "name": c.name, "currency": c.currency}
                         for c in Country.objects.filter(is_active=True)]
    return Response(data)


@api_view(["GET"])
@permission_classes([AllowAny])
def policy(request, kind):
    doc = get_object_or_404(PolicyDocument, kind=kind, is_current=True)
    return Response({"kind": doc.kind, "version": doc.version, "title": doc.title, "content": doc.content,
                     "published_at": doc.published_at})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def accept_policy(request, kind):
    """Record that the user accepted the current version (e.g. after an update)."""
    doc = get_object_or_404(PolicyDocument, kind=kind, is_current=True)
    ConsentRecord.objects.create(user=request.user, policy_kind=kind, policy_version=doc.version,
                                 ip_address=client_ip(request))
    return Response({"accepted": kind, "version": doc.version}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([ReportThrottle])
def privacy_requests(request):
    """GET my requests. POST {kind: access|correction|deletion|objection, details}."""
    if request.method == "GET":
        rows = DataRequest.objects.filter(user=request.user)
        return Response([{"id": r.id, "kind": r.kind, "status": r.status, "response": r.response,
                          "created_at": r.created_at, "due_at": r.due_at} for r in rows])
    kind = str(request.data.get("kind") or "")
    if kind not in dict(DataRequest.KINDS):
        return bad("kind must be access, correction, deletion or objection")
    if DataRequest.objects.filter(user=request.user, kind=kind, status__in=["open", "in_progress"]).exists():
        return bad("You already have an open request of this kind.")
    dr = DataRequest.objects.create(user=request.user, user_email=request.user.email, kind=kind,
                                    details=str(request.data.get("details") or "")[:5000],
                                    due_at=timezone.now() + timedelta(days=30))
    return Response({"id": dr.id, "kind": dr.kind, "status": dr.status, "due_at": dr.due_at,
                     "note": "For a copy of your data you can also download it now at /privacy/export/."}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@throttle_classes([ReportThrottle])
def privacy_export(request):
    """Download everything ESOKONI holds about me (JSON)."""
    from ..services.audit import record
    record(request, "privacy.self_export", ("user", request.user.pk, request.user.email), actor=request.user)
    resp = Response(privacy.export_user_data(request.user))
    resp["Content-Disposition"] = f'attachment; filename="esokoni-my-data-{timezone.localdate()}.json"'
    return resp
