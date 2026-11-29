from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.listings.filters import apply_filters
from apps.listings.models import Listing
from apps.listings.serializers import ListingCardSerializer

from .models import Favourite, SavedSearch
from .serializers import FavouriteSerializer, SavedSearchSerializer


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
def toggle_favourite(request, public_reference):
    """POST saves the ad, DELETE removes it. /listings/<reference>/favourite/"""
    if request.method == "DELETE":
        Favourite.objects.filter(user=request.user, listing__public_reference=public_reference).delete()
        return Response({"saved": False})
    listing = get_object_or_404(Listing.objects.live(), public_reference=public_reference)
    Favourite.objects.get_or_create(user=request.user, listing=listing)
    return Response({"saved": True}, status=201)


class FavouriteViewSet(mixins.ListModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = FavouriteSerializer

    def get_queryset(self):
        qs = Favourite.objects.filter(user=self.request.user)
        cat = self.request.query_params.get("category")
        if cat:
            from apps.categories.models import Category
            from apps.categories.serializers import descendant_ids
            c = Category.objects.filter(id=int(cat)).first() if str(cat).isdigit() else Category.objects.filter(slug=cat).first()
            qs = qs.filter(listing__category_id__in=descendant_ids(c)) if c else qs.none()
        return (qs
                .select_related("listing__category", "listing__district", "listing__town", "listing__locality",
                                "listing__seller", "listing__business")
                .prefetch_related("listing__photos"))

    @action(detail=False, methods=["get"])
    def groups(self, request):
        """Saved adverts grouped by main category: Property, Vehicles, Electronics..."""
        groups = {}
        for f in Favourite.objects.filter(user=request.user).select_related("listing__category__parent"):
            top = f.listing.category
            while top.parent_id:
                top = top.parent
            g = groups.setdefault(top.id, {"category": {"id": top.id, "name": top.name, "slug": top.slug}, "count": 0})
            g["count"] += 1
        return Response(sorted(groups.values(), key=lambda g: -g["count"]))

    @action(detail=False, methods=["get"])
    def ids(self, request):
        """Just the saved references, so the app can draw filled hearts."""
        refs = Favourite.objects.filter(user=request.user).values_list("listing__public_reference", flat=True)
        return Response(list(refs))


class SavedSearchViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SavedSearchSerializer

    def get_queryset(self):
        return SavedSearch.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        limit = getattr(settings, "ESOKONI_MAX_SAVED_SEARCHES", 20)
        if SavedSearch.objects.filter(user=self.request.user).count() >= limit:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"detail": f"You can keep up to {limit} saved searches."})
        serializer.save(user=self.request.user, last_checked_at=timezone.now())

    @action(detail=True, methods=["get"])
    def results(self, request, pk=None):
        search = self.get_object()
        qs = apply_filters(Listing.objects.live().select_related("category", "district", "town", "locality", "seller", "business")
                           .prefetch_related("photos"), search.params)
        page = self.paginate_queryset(qs)
        data = ListingCardSerializer(page, many=True, context={"request": request}).data
        return self.get_paginated_response(data)
