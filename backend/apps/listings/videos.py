"""Advert videos (Stage 8B).

  GET    my/listings/<ref>/videos/            the seller's videos (any status)
  POST   my/listings/<ref>/videos/            multipart "file" (mp4, mov, webm, 3gp) or {"url": YouTube/Vimeo}
  DELETE my/listings/<ref>/videos/<id>/
  GET    moderation/videos/?status=pending    staff queue
  POST   moderation/videos/<id>/review/       {"action": "approve"|"reject", "reason": "..."}
Public advert pages only show approved videos. Approving an advert approves its waiting videos.
"""
import re

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.administration.permissions import AdminPermission

from .models import Listing, ListingVideo

YOUTUBE = re.compile(r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/)|youtu\.be/)"
                     r"([A-Za-z0-9_-]{11})")
VIMEO = re.compile(r"^https?://(?:www\.)?(?:player\.)?vimeo\.com/(?:video/)?(\d{6,12})")
FORMATS = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
           ".3gp": "video/3gpp"}


def max_videos():
    return int(getattr(settings, "ESOKONI_MAX_VIDEOS", 1))


def max_mb():
    return int(getattr(settings, "ESOKONI_MAX_VIDEO_MB", 50))


def parse_link(url):
    url = (url or "").strip()
    m = YOUTUBE.match(url)
    if m:
        return "youtube", f"https://www.youtube.com/embed/{m.group(1)}"
    m = VIMEO.match(url)
    if m:
        return "vimeo", f"https://player.vimeo.com/video/{m.group(1)}"
    return None, None


def check_file(f):
    """Checks the extension, the size and the file's first bytes (not just its name)."""
    name = (f.name or "").lower()
    ext = name[name.rfind("."):] if "." in name else ""
    if ext not in FORMATS:
        return None, "Upload an MP4, MOV, WEBM or 3GP video."
    if f.size > max_mb() * 1024 * 1024:
        return None, f"Videos must be at most {max_mb()} MB. Shorten it, or share a YouTube link instead."
    head = f.read(12)
    f.seek(0)
    is_iso = len(head) >= 8 and head[4:8] == b"ftyp"          # mp4 / mov / 3gp
    is_webm = head[:4] == b"\x1a\x45\xdf\xa3"
    if not (is_iso or is_webm) or (ext == ".webm") != is_webm:
        return None, "This file is not a real video of that type."
    return FORMATS[ext], ""


class VideoSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    class Meta:
        model = ListingVideo
        fields = ["id", "provider", "file", "embed_url", "external_url", "caption", "status", "rejection_reason",
                  "size_bytes", "created_at"]

    def get_file(self, obj):
        if not obj.file:
            return None
        req = self.context.get("request")
        return req.build_absolute_uri(obj.file.url) if req else obj.file.url


class PublicVideoSerializer(VideoSerializer):
    class Meta(VideoSerializer.Meta):
        fields = ["id", "provider", "file", "embed_url", "caption"]


def _own(request, ref):
    return get_object_or_404(Listing, public_reference=ref, seller=request.user)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def my_videos(request, ref):
    listing = _own(request, ref)
    if request.method == "GET":
        return Response(VideoSerializer(listing.videos.all(), many=True, context={"request": request}).data)
    if listing.status in ("archived", "sold", "expired"):
        return Response({"detail": "Renew or reopen the advert before adding a video."}, status=400)
    if listing.videos.exclude(status="rejected").count() >= max_videos():
        return Response({"detail": f"An advert can have {max_videos()} video(s). Delete the current one first.",
                         "code": "video_limit"}, status=400)
    caption = str(request.data.get("caption") or "")[:180]
    f = request.FILES.get("file")
    if f:
        ctype, problem = check_file(f)
        if problem:
            return Response({"file": [problem]}, status=400)
        v = ListingVideo.objects.create(listing=listing, file=f, provider="upload", content_type=ctype,
                                        size_bytes=f.size, caption=caption)
    else:
        provider, embed = parse_link(request.data.get("url"))
        if not provider:
            return Response({"url": ["Give a video file, or a YouTube or Vimeo link."]}, status=400)
        v = ListingVideo.objects.create(listing=listing, external_url=str(request.data.get("url")).strip()[:200],
                                        embed_url=embed, provider=provider, caption=caption)
    note = ("It will show on your advert after a quick check." if listing.status == "published"
            else "It will be checked together with your advert.")
    return Response({**VideoSerializer(v, context={"request": request}).data, "detail": f"Video added. {note}"},
                    status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def my_video_detail(request, ref, pk):
    listing = _own(request, ref)
    v = get_object_or_404(ListingVideo, pk=pk, listing=listing)
    if v.file:
        v.file.delete(save=False)
    v.delete()
    return Response(status=204)


class ModerationVideoSerializer(VideoSerializer):
    listing_reference = serializers.CharField(source="listing.public_reference", read_only=True)
    listing_title = serializers.CharField(source="listing.title", read_only=True)
    listing_status = serializers.CharField(source="listing.status", read_only=True)

    class Meta(VideoSerializer.Meta):
        fields = VideoSerializer.Meta.fields + ["listing_reference", "listing_title", "listing_status"]


@api_view(["GET"])
@permission_classes([AdminPermission.require("listings.view")])
def moderation_queue(request):
    status = request.query_params.get("status", "pending")
    qs = ListingVideo.objects.filter(status=status).select_related("listing").order_by("created_at")[:200]
    return Response(ModerationVideoSerializer(qs, many=True, context={"request": request}).data)


@api_view(["POST"])
@permission_classes([AdminPermission.require("listings.moderate")])
@transaction.atomic
def review(request, pk):
    v = get_object_or_404(ListingVideo.objects.select_related("listing", "listing__seller"), pk=pk)
    action = request.data.get("action")
    reason = str(request.data.get("reason") or "").strip()
    if action not in ("approve", "reject"):
        return Response({"detail": "Action must be approve or reject."}, status=400)
    if action == "reject" and not reason:
        return Response({"detail": "Give a reason so the seller can fix it."}, status=400)
    before = v.status
    v.status = "approved" if action == "approve" else "rejected"
    v.rejection_reason = reason if action == "reject" else ""
    v.reviewed_by, v.reviewed_at = request.user, timezone.now()
    v.save()
    from apps.administration.services import audit
    audit.record(request, f"video.{action}", ("video", v.pk, v.listing.public_reference),
                 before={"status": before}, after={"status": v.status}, reason=reason)
    if action == "reject":
        from apps.notifications.services import notify
        notify(v.listing.seller, "moderation", "Your advert video was not accepted",
               f"Video on '{v.listing.title}': {reason}", f"/listings/{v.listing.public_reference}")
    return Response(ModerationVideoSerializer(v, context={"request": request}).data)


def approve_pending_for(listing, actor):
    """Called when an advert is approved: its waiting videos go live with it."""
    return listing.videos.filter(status="pending").update(status="approved", reviewed_by=actor,
                                                          reviewed_at=timezone.now())
