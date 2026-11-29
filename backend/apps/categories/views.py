from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Category
from .serializers import CategorySerializer, CategoryDetailSerializer


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /categories/ -> full active tree. GET /categories/<slug>/ -> form schema."""
    permission_classes = [AllowAny]
    lookup_field = "slug"
    pagination_class = None
    queryset = Category.objects.filter(is_active=True).select_related("parent").prefetch_related("dynamic_fields")

    def get_serializer_class(self):
        return CategoryDetailSerializer if self.action == "retrieve" else CategorySerializer

    def list(self, request, *args, **kwargs):
        cats = list(Category.objects.filter(is_active=True).order_by("sort_order", "name"))
        by_parent = {}
        for c in cats:
            by_parent.setdefault(c.parent_id, []).append(c)
        for c in cats:
            c._active_children = by_parent.get(c.id, [])
        active_ids = {c.id for c in cats}
        roots = [c for c in cats if c.parent_id is None or c.parent_id not in active_ids]
        return Response(CategorySerializer(roots, many=True).data)
