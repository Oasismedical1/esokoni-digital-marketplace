from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework import serializers

from apps.businesses.models import Business, BusinessStatus
from apps.businesses.permissions import can_manage_listings
from apps.categories.models import Category, CategoryFieldValue
from apps.categories.serializers import fields_for_category

from .models import Listing, ListingImage, ModerationLog


# ---------- small helpers ----------

def _abs(request, f):
    if not f:
        return None
    try:
        url = f.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request else url


def _check_number_rules(field, num):
    if field.min_value is not None and num < field.min_value:
        raise serializers.ValidationError(f"{field.label} must be at least {field.min_value:g}.")
    if field.max_value is not None and num > field.max_value:
        raise serializers.ValidationError(f"{field.label} must be at most {field.max_value:g}.")


def clean_attribute(field, raw):
    """Validate one category detail against its type and the rules set by admins.
    Returns the text to store. Several choices are stored as 'A|B'."""
    import re
    if isinstance(raw, (list, tuple)):
        value = "|".join(str(x).strip() for x in raw if str(x).strip())
    else:
        value = "" if raw is None else str(raw).strip()
    if value == "":
        return ""
    t = field.field_type
    if t in ("number", "measurement"):
        try:
            num = Decimal(value.replace(",", ""))
        except InvalidOperation:
            raise serializers.ValidationError(f"{field.label} must be a number" + (f" (in {field.unit})" if field.unit else "") + ".")
        if t == "number" and num != num.to_integral_value():
            raise serializers.ValidationError(f"{field.label} must be a whole number.")
        _check_number_rules(field, num)
        if t == "number" or num == num.to_integral_value():
            return str(int(num))
        return str(num.normalize())
    if t == "decimal":
        try:
            num = Decimal(value.replace(",", ""))
        except InvalidOperation:
            raise serializers.ValidationError(f"{field.label} must be a number.")
        _check_number_rules(field, num)
        return str(num)
    if t == "boolean":
        low = value.lower()
        if low in ("1", "true", "yes", "on"):
            return "true"
        if low in ("0", "false", "no", "off"):
            return "false"
        raise serializers.ValidationError(f"{field.label} must be yes or no.")
    options = [o.strip() for o in (field.choices or "").splitlines() if o.strip()]
    if t == "choice":
        for o in options:
            if o.lower() == value.lower():
                return o
        raise serializers.ValidationError(f"{field.label} must be one of: {', '.join(options)}.")
    if t == "multichoice":
        picked = []
        for part in [p.strip() for p in value.replace(",", "|").split("|") if p.strip()]:
            match = next((o for o in options if o.lower() == part.lower()), None)
            if match is None:
                raise serializers.ValidationError(f"{field.label}: '{part}' is not one of: {', '.join(options)}.")
            if match not in picked:
                picked.append(match)
        return "|".join(picked)
    if t == "date":
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            raise serializers.ValidationError(f"{field.label} must be a date (YYYY-MM-DD).")
    if t == "location":
        from apps.locations.models import District
        d = (District.objects.filter(pk=int(value)) if value.isdigit() else District.objects.filter(slug=value)).first()
        if d is None:
            raise serializers.ValidationError(f"{field.label} must be a district.")
        return d.slug
    limit = field.max_length or 500
    if len(value) > limit:
        raise serializers.ValidationError(f"{field.label} must be at most {limit} characters.")
    if field.pattern and not re.fullmatch(field.pattern, value):
        raise serializers.ValidationError(f"{field.label} is not in the expected format.")
    return value


# ---------- read serializers ----------

class ListingImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()

    class Meta:
        model = ListingImage
        fields = ["id", "image", "thumbnail", "caption", "is_primary", "sort_order"]

    def get_image(self, obj):
        return _abs(self.context.get("request"), obj.image)

    def get_thumbnail(self, obj):
        return _abs(self.context.get("request"), obj.thumbnail) or _abs(self.context.get("request"), obj.image)


def _primary_photo(listing):
    photos = list(listing.photos.all())  # uses prefetch when present
    for p in photos:
        if p.is_primary:
            return p
    return photos[0] if photos else None


def _seller_rating(user):
    """Stage 8D: average stars from buyers who received an order, or None."""
    try:
        from apps.orders.services import rating_for
    except ImportError:
        return None
    return rating_for(user)


class ListingCardSerializer(serializers.ModelSerializer):
    """Compact form used in search results and grids."""
    category = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    photo = serializers.SerializerMethodField()
    listing_type_display = serializers.CharField(source="get_listing_type_display", read_only=True)
    seller_verified = serializers.SerializerMethodField()
    price_label = serializers.CharField(read_only=True)
    badges = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = ["public_reference", "title", "price", "currency", "negotiable", "price_type", "price_label", "listing_type",
                  "listing_type_display", "condition", "category", "location", "photo", "is_featured",
                  "seller_verified", "published_at", "views_count", "badges"]

    def get_badges(self, obj):
        out = []
        if obj.is_featured:
            out.append("featured")
        if obj.is_urgent:
            out.append("urgent")
        if obj.is_highlighted:
            out.append("highlighted")
        return out

    def get_category(self, obj):
        return {"id": obj.category_id, "name": obj.category.name, "slug": obj.category.slug}

    def get_location(self, obj):
        parts = [p.name for p in (obj.locality, obj.town, obj.district) if p]
        return ", ".join(parts) or obj.location_text

    def get_photo(self, obj):
        p = _primary_photo(obj)
        if not p:
            return None
        req = self.context.get("request")
        return _abs(req, p.thumbnail) or _abs(req, p.image)

    def get_seller_verified(self, obj):
        """True only while a verification is valid: verified business, or a person whose
        identity verification (Stage 7) is current. A phone check alone is not enough."""
        if obj.business_id and obj.business and obj.business.status == BusinessStatus.VERIFIED:
            return True
        from apps.administration.services.verification import is_identity_verified
        return is_identity_verified(obj.seller)


class ListingDetailSerializer(ListingCardSerializer):
    photos = ListingImageSerializer(many=True, read_only=True)
    specifications = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    business = serializers.SerializerMethodField()
    condition_display = serializers.CharField(source="get_condition_display", read_only=True)
    advertiser_role_display = serializers.CharField(source="get_advertiser_role_display", read_only=True)
    disclaimer = serializers.SerializerMethodField()
    videos = serializers.SerializerMethodField()
    ordering = serializers.SerializerMethodField()

    class Meta(ListingCardSerializer.Meta):
        fields = ListingCardSerializer.Meta.fields + [
            "description", "quantity", "condition_display", "district", "town", "locality",
            "location_text", "photos", "videos", "specifications", "seller", "business", "expires_at",
            "advertiser_role", "advertiser_role_display", "disclaimer", "ordering"]

    video_statuses = ("approved",)

    def get_videos(self, obj):
        from .videos import PublicVideoSerializer, VideoSerializer
        ser = PublicVideoSerializer if self.video_statuses == ("approved",) else VideoSerializer
        rows = [v for v in obj.videos.all() if v.status in self.video_statuses]
        return ser(rows, many=True, context=self.context).data

    def get_specifications(self, obj):
        values = {v.field_id: v.value for v in obj.field_values.all()}
        out = []
        for f in fields_for_category(obj.category):
            if values.get(f.id):
                out.append({"key": f.key, "label": f.label, "value": values[f.id], "field_type": f.field_type})
        return out

    def get_seller(self, obj):
        u = obj.seller
        profile = getattr(u, "esokoni_profile", None)
        name = (profile.display_name if profile and profile.display_name else "") or u.first_name or "Seller"
        from apps.sellers.models import public_id_for
        return {"id": u.id, "public_id": str(public_id_for(u)), "name": name, "account_type": u.account_type,
                "phone_verified": u.phone_verified, "member_since": u.date_joined,
                "rating": _seller_rating(u)}

    def get_business(self, obj):
        b = obj.business
        if not b:
            return None
        return {"id": b.id, "name": b.name, "slug": b.slug, "verified": b.status == BusinessStatus.VERIFIED,
                "logo": _abs(self.context.get("request"), b.logo)}

    def get_ordering(self, obj):
        """Stage 8D: what the "Order now" box needs, or None when the advert takes no orders."""
        try:
            from apps.orders.services import public_settings
        except ImportError:
            return None
        return public_settings(obj)

    def get_disclaimer(self, obj):
        parts = []
        if obj.advertiser_role == "agent":
            parts.append("This advert is placed by an agent, not the owner. Ask to see the owner's authorisation.")
        if obj.category and any(w in obj.category.slug for w in ("land", "plot", "house", "property", "real-estate")):
            parts.append("Details are supplied by the advertiser. ESOKONI has not confirmed legal ownership. "
                         "Check the title at the land registry and never pay before visiting the property.")
        return " ".join(parts)


class OwnerListingSerializer(ListingDetailSerializer):
    """What the seller sees about their own ad: includes status and review notes."""
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    attributes = serializers.SerializerMethodField()
    inquiries_count = serializers.SerializerMethodField()
    video_statuses = ("pending", "approved", "rejected")  # the seller sees every video and why one was refused

    class Meta(ListingDetailSerializer.Meta):
        fields = ListingDetailSerializer.Meta.fields + [
            "status", "status_display", "review_notes", "submitted_at", "sold_at", "attributes", "authorisation_note",
            "inquiries_count", "created_at", "updated_at"]

    def get_attributes(self, obj):
        return {v.field.key: v.value for v in obj.field_values.select_related("field")}

    def get_inquiries_count(self, obj):
        rel = getattr(obj, "inquiries", None)
        return rel.count() if rel is not None else 0


# ---------- write serializer ----------

class ListingWriteSerializer(serializers.ModelSerializer):
    attributes = serializers.DictField(required=False, write_only=True)
    business = serializers.PrimaryKeyRelatedField(queryset=Business.objects.all(), required=False, allow_null=True)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.filter(is_active=True))

    def validate_category(self, value):
        if value.is_prohibited:
            raise serializers.ValidationError("Adverts in this category are not accepted on ESOKONI.")
        return value

    class Meta:
        model = Listing
        fields = ["category", "listing_type", "title", "description", "price", "price_type", "currency", "negotiable",
                  "condition", "quantity", "district", "town", "locality", "location_text", "business",
                  "advertiser_role", "authorisation_note", "attributes"]

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 5:
            raise serializers.ValidationError("Title is too short.")
        return value

    def validate_description(self, value):
        if len(value.strip()) < 20:
            raise serializers.ValidationError("Describe the item in at least 20 characters.")
        return value.strip()

    def validate_price(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Price cannot be negative.")
        return value

    def validate_currency(self, value):
        return (value or "UGX").upper()

    def validate_business(self, value):
        if value is None:
            return None
        user = self.context["request"].user
        if not (value.owner_id == user.id or can_manage_listings(value, user) or user.is_staff):
            raise serializers.ValidationError("You cannot post for this business.")
        if value.status in (BusinessStatus.SUSPENDED, BusinessStatus.REJECTED) or not value.is_active:
            raise serializers.ValidationError("This business cannot post advertisements right now.")
        return value

    def validate(self, attrs):
        inst = self.instance
        # price rules: fixed and negotiable need a number; the others must not have one
        if "price_type" in attrs or "negotiable" in attrs or "price" in attrs:
            ptype = attrs.get("price_type")
            if ptype is None:
                if "negotiable" in attrs:
                    ptype = "negotiable" if attrs["negotiable"] else "fixed"
                else:
                    ptype = inst.price_type if inst else "negotiable"
            price = attrs.get("price", inst.price if inst else None)
            if ptype in ("fixed", "negotiable") and price is None:
                raise serializers.ValidationError({"price": "Enter a price, or choose 'Price on request' or 'Contact seller'."})
            attrs["price_type"] = ptype
            attrs["negotiable"] = ptype == "negotiable"
            if ptype in ("on_request", "contact"):
                attrs["price"] = None
            elif ptype == "free":
                attrs["price"] = 0
        district = attrs.get("district", inst.district if inst else None)
        town = attrs.get("town", inst.town if inst else None)
        locality = attrs.get("locality", inst.locality if inst else None)
        if town and district and town.district_id != district.id:
            raise serializers.ValidationError({"town": "Town is not in the selected district."})
        if town and not district:
            attrs["district"] = town.district
        if locality and town and locality.town_id != town.id:
            raise serializers.ValidationError({"locality": "Area is not in the selected town."})
        if locality and not town:
            attrs["town"] = locality.town
            attrs["district"] = locality.town.district

        category = attrs.get("category", inst.category if inst else None)
        ltype = attrs.get("listing_type", inst.listing_type if inst else None)
        if category is not None and category.allowed_listing_types and ltype not in category.allowed_listing_types:
            raise serializers.ValidationError({"listing_type": f"This category accepts: {', '.join(category.allowed_listing_types)}."})
        raw = attrs.get("attributes")
        if raw is not None and category is not None:
            defs = {f.key: f for f in fields_for_category(category)}
            cleaned, errors = {}, {}
            for key, val in raw.items():
                f = defs.get(key)
                if f is None:
                    errors[key] = "Not a detail of this category."
                    continue
                try:
                    cleaned[key] = clean_attribute(f, val)
                except serializers.ValidationError as e:
                    errors[key] = e.detail[0] if isinstance(e.detail, list) else e.detail
            if errors:
                raise serializers.ValidationError({"attributes": errors})
            attrs["attributes"] = cleaned
        return attrs

    def _save_attributes(self, listing, cleaned, replace_category=False):
        if replace_category:
            # category changed: drop details that no longer apply
            keep = {f.id for f in fields_for_category(listing.category)}
            listing.field_values.exclude(field_id__in=keep).delete()
        if cleaned is None:
            return
        defs = {f.key: f for f in fields_for_category(listing.category)}
        for key, value in cleaned.items():
            f = defs[key]
            if value == "":
                CategoryFieldValue.objects.filter(listing=listing, field=f).delete()
            else:
                CategoryFieldValue.objects.update_or_create(listing=listing, field=f, defaults={"value": value})

    @transaction.atomic
    def create(self, validated_data):
        cleaned = validated_data.pop("attributes", None)
        user = self.context["request"].user
        if validated_data.get("price") is None and "price_type" not in validated_data:
            validated_data["price_type"] = "contact"
        if "advertiser_role" not in validated_data:
            validated_data["advertiser_role"] = {"agent": "agent", "dealer": "dealer"}.get(
                getattr(user, "account_type", ""), "business" if validated_data.get("business") else "owner")
        listing = Listing.objects.create(seller=user, created_by=user, last_modified_by=user,
                                         status="draft", **validated_data)
        self._save_attributes(listing, cleaned)
        return listing

    @transaction.atomic
    def update(self, instance, validated_data):
        cleaned = validated_data.pop("attributes", None)
        old_category = instance.category_id
        instance._old_price = instance.price
        changed = []
        for k, v in validated_data.items():
            if getattr(instance, k) != v:
                changed.append(k)
            setattr(instance, k, v)
        instance.last_modified_by = self.context["request"].user
        instance.save()
        self._save_attributes(instance, cleaned, replace_category=instance.category_id != old_category)
        instance._changed_fields = changed
        return instance


class PhotoUploadSerializer(serializers.Serializer):
    image = serializers.ImageField()
    caption = serializers.CharField(max_length=180, required=False, allow_blank=True)
    is_primary = serializers.BooleanField(required=False, default=False)


class ModerationLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = ModerationLog
        fields = ["id", "action", "from_status", "to_status", "reason", "actor_email", "created_at"]


class ModerationListingSerializer(OwnerListingSerializer):
    seller_email = serializers.EmailField(source="seller.email", read_only=True)
    seller_phone = serializers.CharField(source="seller.phone_number", read_only=True)
    history = ModerationLogSerializer(source="moderation_logs", many=True, read_only=True)

    class Meta(OwnerListingSerializer.Meta):
        fields = OwnerListingSerializer.Meta.fields + ["seller_email", "seller_phone", "history"]
