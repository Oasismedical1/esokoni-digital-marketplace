from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Country, District, Town
from .serializers import DistrictSerializer, TownSerializer, LocalitySerializer


@api_view(["GET"])
@permission_classes([AllowAny])
def countries(request):
    return Response([{"id": c.id, "code": c.code, "name": c.name, "currency": c.currency}
                     for c in Country.objects.filter(is_active=True)])


@api_view(["GET"])
@permission_classes([AllowAny])
def districts(request):
    """?country=UG &region=<id>"""
    qs = District.objects.filter(is_active=True)
    if request.query_params.get("country"):
        qs = qs.filter(region__country__code__iexact=request.query_params["country"])
    if str(request.query_params.get("region") or "").isdigit():
        qs = qs.filter(region_id=int(request.query_params["region"]))
    return Response(DistrictSerializer(qs, many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def district_towns(request, pk):
    d = get_object_or_404(District, pk=pk, is_active=True)
    return Response(TownSerializer(d.towns.filter(is_active=True), many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def town_localities(request, pk):
    t = get_object_or_404(Town, pk=pk, is_active=True)
    return Response(LocalitySerializer(t.localities.filter(is_active=True), many=True).data)
