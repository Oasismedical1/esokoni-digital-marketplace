from rest_framework import serializers

from .models import Category, CategoryField


class CategoryFieldSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()

    class Meta:
        model = CategoryField
        fields = ["id", "key", "label", "field_type", "is_required", "options", "sort_order", "unit", "help_text",
                  "min_value", "max_value", "max_length"]

    def get_options(self, obj):
        if obj.field_type not in ("choice", "multichoice"):
            return []
        return [line.strip() for line in (obj.choices or "").splitlines() if line.strip()]


class CategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "icon", "sort_order", "children"]

    def get_children(self, obj):
        kids = getattr(obj, "_active_children", [])
        return CategorySerializer(kids, many=True).data


class CategoryDetailSerializer(serializers.ModelSerializer):
    """Everything the website/app needs to draw the 'Post advertisement' form."""
    fields_schema = serializers.SerializerMethodField()
    breadcrumb = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "icon", "breadcrumb", "children", "fields_schema",
                  "allowed_listing_types", "is_prohibited"]

    def get_fields_schema(self, obj):
        return CategoryFieldSerializer(fields_for_category(obj), many=True).data

    def get_breadcrumb(self, obj):
        chain, node = [], obj
        while node is not None:
            chain.insert(0, {"id": node.id, "name": node.name, "slug": node.slug})
            node = node.parent
        return chain

    def get_children(self, obj):
        return [{"id": c.id, "name": c.name, "slug": c.slug, "icon": c.icon}
                for c in obj.children.filter(is_active=True)]


def fields_for_category(category):
    """Fields defined on the category AND its parents (a 'Cars' subcategory
    inherits fields set on 'Vehicles'). Child definitions win on key clashes."""
    chain, node = [], category
    while node is not None:
        chain.insert(0, node)
        node = node.parent
    by_key = {}
    for cat in chain:
        for f in cat.dynamic_fields.all():
            by_key[f.key] = f
    return sorted(by_key.values(), key=lambda f: (f.sort_order, f.label))


def descendant_ids(category):
    """Category id plus all active sub-category ids (any depth)."""
    ids, frontier = [category.id], [category.id]
    while frontier:
        frontier = list(Category.objects.filter(parent_id__in=frontier, is_active=True).values_list("id", flat=True))
        ids.extend(frontier)
    return ids
