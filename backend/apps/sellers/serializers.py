from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import UserProfile
from apps.listings.models import Listing

User = get_user_model()


def _abs(request, f):
    if not f:
        return None
    try:
        url = f.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request else url


def location_of(profile):
    parts = [p.name for p in (profile.location_locality, profile.location_town, profile.location_district) if p]
    return ", ".join(parts) or profile.district


class SellerMeSerializer(serializers.ModelSerializer):
    """GET/PATCH /sellers/me/ - the signed-in user's own seller profile."""
    first_name = serializers.CharField(source="user.first_name", max_length=100, required=False)
    last_name = serializers.CharField(source="user.last_name", max_length=100, required=False)
    phone_number = serializers.CharField(source="user.phone_number", max_length=30, required=False, allow_blank=True)
    account_type = serializers.ChoiceField(source="user.account_type", choices=User.ACCOUNT_TYPES, required=False)
    email = serializers.EmailField(source="user.email", read_only=True)
    phone_verified = serializers.BooleanField(source="user.phone_verified", read_only=True)
    email_verified = serializers.BooleanField(source="user.email_verified", read_only=True)
    member_since = serializers.DateTimeField(source="user.date_joined", read_only=True)
    avatar = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ["first_name", "last_name", "email", "phone_number", "whatsapp_number", "preferred_contact",
                  "account_type", "display_name", "bio", "avatar", "location_district", "location_town",
                  "location_locality", "location", "areas_of_operation", "phone_verified", "email_verified",
                  "member_since"]

    def get_avatar(self, obj):
        return _abs(self.context.get("request"), obj.avatar)

    def get_location(self, obj):
        return location_of(obj)

    def validate(self, attrs):
        d = attrs.get("location_district", self.instance.location_district if self.instance else None)
        t = attrs.get("location_town", self.instance.location_town if self.instance else None)
        loc = attrs.get("location_locality", self.instance.location_locality if self.instance else None)
        if t and d and t.district_id != d.id:
            raise serializers.ValidationError({"location_town": "Town is not in the selected district."})
        if loc and t and loc.town_id != t.id:
            raise serializers.ValidationError({"location_locality": "Area is not in the selected town."})
        if t and not d:
            attrs["location_district"] = t.district
        if loc and not t:
            attrs["location_town"] = loc.town
            attrs["location_district"] = loc.town.district
        return attrs

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        user = instance.user
        for k, v in user_data.items():
            setattr(user, k, v)
        if user_data:
            if "phone_number" in user_data and user_data["phone_number"] != user.__class__.objects.get(pk=user.pk).phone_number:
                user.phone_verified = False  # a new number must be verified again
                from apps.administration.services.risk import on_contact_change
                on_contact_change(user, "phone number changed")
            user.save()
        for k, v in validated_data.items():
            setattr(instance, k, v)
        if instance.location_district and not instance.district:
            instance.district = instance.location_district.name
        instance.save()
        return instance


class SellerPublicSerializer(serializers.ModelSerializer):
    """What anyone can see about a seller. No phone, email or WhatsApp here:
    contact goes through the listing contact button."""
    id = serializers.IntegerField(source="user.id", read_only=True)
    public_id = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    account_type = serializers.CharField(source="user.account_type", read_only=True)
    phone_verified = serializers.BooleanField(source="user.phone_verified", read_only=True)
    member_since = serializers.DateTimeField(source="user.date_joined", read_only=True)
    avatar = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    live_listings = serializers.SerializerMethodField()
    businesses = serializers.SerializerMethodField()
    response_rate = serializers.SerializerMethodField()
    identity_verified = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ["id", "public_id", "name", "account_type", "bio", "avatar", "location", "areas_of_operation",
                  "phone_verified", "identity_verified", "member_since", "live_listings", "businesses", "response_rate"]

    def get_identity_verified(self, obj):
        from apps.administration.services.verification import is_identity_verified
        return is_identity_verified(obj.user)

    def get_response_rate(self, obj):
        """Share of enquiries (last 90 days) the seller answered. Shown once there are 3+."""
        from datetime import timedelta
        from django.utils import timezone
        from apps.inquiries.models import Inquiry
        qs = Inquiry.objects.filter(listing__seller=obj.user, created_at__gte=timezone.now() - timedelta(days=90)).exclude(status="spam")
        total = qs.count()
        if total < 3:
            return None
        return round(100 * qs.filter(responded_at__isnull=False).count() / total)

    def get_public_id(self, obj):
        from .models import public_id_for
        return str(public_id_for(obj.user))

    def get_name(self, obj):
        return obj.display_name or obj.user.first_name or "Seller"

    def get_avatar(self, obj):
        return _abs(self.context.get("request"), obj.avatar)

    def get_location(self, obj):
        return location_of(obj)

    def get_live_listings(self, obj):
        return Listing.objects.live().filter(seller=obj.user).count()

    def get_businesses(self, obj):
        from apps.businesses.models import Business, BusinessStatus
        return [{"id": b.id, "name": b.name, "slug": b.slug}
                for b in Business.objects.filter(owner=obj.user, is_active=True, status=BusinessStatus.VERIFIED)]
