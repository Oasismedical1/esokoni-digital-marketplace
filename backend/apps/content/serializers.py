from rest_framework import serializers

from .models import Banner, Page


def _abs(request, f):
    if not f:
        return None
    return request.build_absolute_uri(f.url) if request is not None else f.url


class BannerSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    mobile_image = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = ["id", "title", "subtitle", "image", "mobile_image", "link", "button_label", "placement"]

    def get_image(self, obj):
        return _abs(self.context.get("request"), obj.image)

    def get_mobile_image(self, obj):
        return _abs(self.context.get("request"), obj.mobile_image)


class BannerAdminSerializer(serializers.ModelSerializer):
    category_slug = serializers.CharField(source="category.slug", read_only=True, default=None)
    # a yes/no box left out of a form keeps its normal default (forms otherwise send "no")
    is_active = serializers.BooleanField(required=False, default=True)

    class Meta:
        model = Banner
        fields = ["id", "title", "subtitle", "image", "mobile_image", "link", "button_label", "placement", "category",
                  "category_slug", "starts_at", "ends_at", "sort_order", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_link(self, value):
        v = (value or "").strip()
        if v and not (v.startswith("/") or v.startswith("https://")):
            raise serializers.ValidationError("Use a site path such as /categories/land, or a full https:// address.")
        return v

    def validate(self, attrs):
        placement = attrs.get("placement", getattr(self.instance, "placement", "home_hero"))
        image = attrs.get("image", getattr(self.instance, "image", None))
        if placement != "site_notice" and not image:
            raise serializers.ValidationError({"image": "This placement needs a picture."})
        if placement == "category_top" and not attrs.get("category", getattr(self.instance, "category", None)):
            raise serializers.ValidationError({"category": "Choose the category this banner belongs to."})
        s, e = attrs.get("starts_at", getattr(self.instance, "starts_at", None)), attrs.get(
            "ends_at", getattr(self.instance, "ends_at", None))
        if s and e and e <= s:
            raise serializers.ValidationError({"ends_at": "The end must be after the start."})
        for f in ("image", "mobile_image"):
            pic = attrs.get(f)
            if pic is not None and pic and pic.size > 3 * 1024 * 1024:
                raise serializers.ValidationError({f: "Banner pictures must be at most 3 MB."})
        return attrs


class PageListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = ["slug", "title", "summary", "show_in_footer", "sort_order"]


class PageSerializer(serializers.ModelSerializer):
    is_published = serializers.BooleanField(required=False, default=True)
    show_in_footer = serializers.BooleanField(required=False, default=True)

    class Meta:
        model = Page
        fields = ["id", "slug", "title", "summary", "body", "is_published", "show_in_footer", "sort_order", "updated_at"]
        read_only_fields = ["id", "updated_at"]
