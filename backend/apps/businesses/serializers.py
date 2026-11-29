import re

from rest_framework import serializers
from .models import Business, BusinessMembership, BusinessDocument, BusinessActivity, BusinessStatus
from apps.listings.models import Listing


def _wa(raw):
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0") and len(digits) == 10:
        digits = "256" + digits[1:]
    return digits


class BusinessPublicSerializer(serializers.ModelSerializer):
    listings_count = serializers.SerializerMethodField()
    verified = serializers.SerializerMethodField()
    whatsapp_url = serializers.SerializerMethodField()
    active_categories = serializers.SerializerMethodField()
    business_type_display = serializers.CharField(source='get_business_type_display', read_only=True)
    verification_note = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = ['id','name','slug','is_spotlight','is_promoted','business_type','business_type_display','description','category','phone','whatsapp','whatsapp_url','email','website','facebook','instagram','tiktok','district','town','locality','physical_address','logo','banner','status','verified','verification_note','is_active','created_at','listings_count','active_categories']
        read_only_fields = ['slug','status','created_at','listings_count','is_spotlight','is_promoted']

    def get_listings_count(self, obj):
        return Listing.objects.live().filter(business=obj).count()

    def get_verified(self, obj):
        return obj.status == BusinessStatus.VERIFIED

    def get_verification_note(self, obj):
        if obj.status == BusinessStatus.VERIFIED:
            return ("ESOKONI checked this business's registration details. This is not a guarantee of "
                    "product quality, ownership or a safe deal.")
        return ""

    def get_whatsapp_url(self, obj):
        wa = _wa(obj.whatsapp or obj.phone)
        return f"https://wa.me/{wa}" if wa else None

    def get_active_categories(self, obj):
        rows = (Listing.objects.live().filter(business=obj)
                .order_by().values('category__id', 'category__name', 'category__slug').distinct())
        return [{'id': r['category__id'], 'name': r['category__name'], 'slug': r['category__slug']} for r in rows]

class BusinessSerializer(BusinessPublicSerializer):
    class Meta(BusinessPublicSerializer.Meta):
        fields = BusinessPublicSerializer.Meta.fields + ['registration_number','rejection_reason','verified_at','owner']
        read_only_fields = BusinessPublicSerializer.Meta.read_only_fields + ['rejection_reason','verified_at','owner']

class BusinessMembershipSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    class Meta:
        model = BusinessMembership
        fields = ['id','business','user','user_email','user_name','role','status','added_by','created_at']
        read_only_fields = ['business','added_by','created_at']

class BusinessDocumentSerializer(serializers.ModelSerializer):
    """Never returns a file address: documents are downloaded through the
    protected /documents/<id>/download/ endpoint only."""
    file = serializers.FileField(write_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = BusinessDocument
        fields = ['id','business','doc_type','file','original_name','content_type','size','notes','uploaded_by','created_at','download_url']
        read_only_fields = ['business','original_name','content_type','size','uploaded_by','created_at','download_url']

    def get_download_url(self, obj):
        path = f"/api/v1/businesses/{obj.business_id}/documents/{obj.id}/download/"
        req = self.context.get('request')
        return req.build_absolute_uri(path) if req else path


class BusinessActivitySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = BusinessActivity
        fields = ['id', 'action', 'detail', 'listing_reference', 'actor_name', 'created_at']

    def get_actor_name(self, obj):
        return (obj.actor.full_name or obj.actor.email) if obj.actor else 'ESOKONI'
