from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.throttles import UploadThrottle
from apps.listings.images import ImageRejected, process_upload
from apps.listings.models import Listing
from apps.listings.views import managed_business_ids

from . import services
from .models import Conversation, Participant
from .serializers import ConversationDetailSerializer, ConversationSerializer, MessageSerializer


class ConversationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET /conversations/?archived=1   GET /conversations/<id>/
    POST /conversations/start/ {listing}   POST /conversations/<id>/messages/ {body, image}"""
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        u = self.request.user
        qs = Conversation.objects.filter(
            Q(participants__user=u) | Q(business_id__in=managed_business_ids(u))).distinct()
        if self.action == "list":
            arch = self.request.query_params.get("archived") in ("1", "true", "yes")
            mine_archived = Participant.objects.filter(user=u, archived=True).values("conversation_id")
            qs = qs.filter(id__in=mine_archived) if arch else qs.exclude(id__in=mine_archived)
            qs = qs.exclude(last_message_at__isnull=True)
        return (qs.select_related("listing", "business", "buyer", "seller")
                .prefetch_related("participants").order_by("-last_message_at", "-id"))

    def get_serializer_class(self):
        return ConversationDetailSerializer if self.action == "retrieve" else ConversationSerializer

    def _mark_read(self, conv):
        Participant.objects.filter(conversation=conv, user=self.request.user).update(last_read_at=timezone.now())

    def retrieve(self, request, *args, **kwargs):
        conv = self.get_object()
        self._mark_read(conv)
        conv = self.get_queryset().get(pk=conv.pk)
        return Response(ConversationDetailSerializer(conv, context={"request": request}).data)

    @action(detail=False, methods=["post"])
    def start(self, request):
        ref = str(request.data.get("listing") or "").strip()
        listing = get_object_or_404(Listing.objects.live(), public_reference=ref)
        try:
            conv, created = services.start_conversation(request.user, listing)
        except services.MessagingError as exc:
            return Response({"detail": str(exc)}, status=400)
        body = str(request.data.get("body") or "").strip()
        if body:
            try:
                services.send_message(conv, request.user, body[:2000])
            except services.MessagingError as exc:
                return Response({"detail": str(exc)}, status=400)
        conv = self.get_queryset().get(pk=conv.pk) if conv.last_message_at else conv
        return Response(ConversationDetailSerializer(conv, context={"request": request}).data,
                        status=201 if created else 200)

    @action(detail=True, methods=["post"], throttle_classes=[UploadThrottle])
    def messages(self, request, pk=None):
        conv = self.get_object()
        body = str(request.data.get("body") or "").strip()[:2000]
        upload = request.FILES.get("image")
        if not body and not upload:
            return Response({"body": ["Write a message or attach a photo."]}, status=400)
        image = None
        if upload:
            try:
                image, _thumb = process_upload(upload)
            except ImageRejected as exc:
                return Response({"image": [str(exc)]}, status=400)
        try:
            msg = services.send_message(conv, request.user, body, image)
        except services.MessagingError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(MessageSerializer(msg, context={"request": request}).data, status=201)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        conv = self.get_object()
        Participant.objects.filter(conversation=conv, user=request.user).update(archived=True)
        return Response({"archived": True})

    @action(detail=True, methods=["post"])
    def unarchive(self, request, pk=None):
        conv = self.get_object()
        Participant.objects.filter(conversation=conv, user=request.user).update(archived=False)
        return Response({"archived": False})

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        n = 0
        for p in Participant.objects.filter(user=request.user, archived=False).select_related("conversation"):
            c = p.conversation
            if c.last_message_at and (p.last_read_at is None or c.last_message_at > p.last_read_at):
                n += 1
        return Response({"unread": n})
