from rest_framework import serializers

from apps.listings.filters import clean_params
from apps.listings.serializers import ListingCardSerializer

from .models import Favourite, SavedSearch


class FavouriteSerializer(serializers.ModelSerializer):
    listing = ListingCardSerializer(read_only=True)
    available = serializers.SerializerMethodField()

    class Meta:
        model = Favourite
        fields = ["id", "listing", "available", "created_at"]

    def get_available(self, obj):
        return obj.listing.is_live


class SavedSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "name", "params", "alerts_enabled", "frequency", "channels", "last_checked_at", "created_at"]
        read_only_fields = ["last_checked_at", "created_at"]

    def validate_channels(self, value):
        if not isinstance(value, list) or any(v not in ("email", "push") for v in value):
            raise serializers.ValidationError("Choose from: email, push (in-app is always on).")
        return sorted(set(value))

    def validate_params(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("params must be an object of search filters.")
        cleaned = clean_params(value)
        if not cleaned:
            raise serializers.ValidationError("Choose at least one search filter.")
        return cleaned
