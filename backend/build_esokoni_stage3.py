# build_esokoni_stage3.py
# Esokoni Stage 3 - One-file builder
# Run from: C:\PROJECTS\esokoni\backend
#   python build_esokoni_stage3.py
# Then:
#   python manage.py makemigrations
#   python manage.py migrate
import pathlib, textwrap

BASE = pathlib.Path(__file__).parent
APPS = BASE / "apps"

def write(path: pathlib.Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"OK: {path.relative_to(BASE)}")

def patch_settings():
    p = BASE / "config" / "settings.py"
    t = p.read_text(encoding="utf-8")
    if '"apps.locations"' not in t and "'apps.locations'" not in t:
        # add after listings if found, else after INSTALLED_APPS =
        if 'apps.listings' in t:
            t = t.replace('apps.listings', 'apps.listings",\n    "apps.locations', 1) if '"apps.listings"' in t else t.replace("'apps.listings'", "'apps.listings',\n    'apps.locations'", 1)
        else:
            t = t.replace("INSTALLED_APPS = [", "INSTALLED_APPS = [\n    \"apps.locations\",", 1)
        p.write_text(t, encoding="utf-8")
        print("OK: config/settings.py -> added apps.locations")
    else:
        print("SKIP: apps.locations already in settings")

# ---------- 1. LOCATIONS APP ----------
write(APPS / "locations" / "__init__.py", "")
write(APPS / "locations" / "apps.py", textwrap.dedent('''\
    from django.apps import AppConfig
    class LocationsConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "apps.locations"
        verbose_name = "Uganda Locations"
'''))

write(APPS / "locations" / "models.py", textwrap.dedent('''\
    from django.db import models

    class District(models.Model):
        name = models.CharField(max_length=100, unique=True)
        slug = models.SlugField(max_length=120, unique=True)
        is_active = models.BooleanField(default=True)
        class Meta:
            ordering = ["name"]
        def __str__(self):
            return self.name

    class Town(models.Model):
        district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="towns")
        name = models.CharField(max_length=120)
        slug = models.SlugField(max_length=140)
        is_active = models.BooleanField(default=True)
        class Meta:
            ordering = ["name"]
            unique_together = ("district", "slug")
        def __str__(self):
            return f"{self.name}, {self.district.name}"

    class Locality(models.Model):
        town = models.ForeignKey(Town, on_delete=models.CASCADE, related_name="localities")
        name = models.CharField(max_length=120)
        slug = models.SlugField(max_length=140)
        is_active = models.BooleanField(default=True)
        class Meta:
            ordering = ["name"]
            unique_together = ("town", "slug")
            verbose_name_plural = "Localities"
        def __str__(self):
            return f"{self.name}, {self.town.name}"
'''))

write(APPS / "locations" / "admin.py", textwrap.dedent('''\
    from django.contrib import admin
    from .models import District, Town, Locality

    @admin.register(District)
    class DistrictAdmin(admin.ModelAdmin):
        list_display = ("name", "is_active")
        list_filter = ("is_active",)
        search_fields = ("name",)
        prepopulated_fields = {"slug": ("name",)}

    @admin.register(Town)
    class TownAdmin(admin.ModelAdmin):
        list_display = ("name", "district", "is_active")
        list_filter = ("district", "is_active")
        search_fields = ("name",)
        prepopulated_fields = {"slug": ("name",)}
        autocomplete_fields = ("district",)

    @admin.register(Locality)
    class LocalityAdmin(admin.ModelAdmin):
        list_display = ("name", "town", "is_active")
        list_filter = ("is_active",)
        search_fields = ("name",)
        prepopulated_fields = {"slug": ("name",)}
        autocomplete_fields = ("town",)
'''))

write(APPS / "locations" / "migrations" / "__init__.py", "")

# Seed command for Uganda districts
write(APPS / "locations" / "management" / "__init__.py", "")
write(APPS / "locations" / "management" / "commands" / "__init__.py", "")
write(APPS / "locations" / "management" / "commands" / "seed_uganda.py", textwrap.dedent('''\
    from django.core.management.base import BaseCommand
    from django.utils.text import slugify
    from apps.locations.models import District, Town

    # Kampala divisions + major districts - add more anytime in admin
    DATA = {
        "Kampala": ["Central", "Kawempe", "Makindye", "Nakawa", "Rubaga"],
        "Wakiso": ["Entebbe", "Kira", "Nansana", "Kajjansi", "Kasangati", "Matugga"],
        "Mukono": ["Mukono Town", "Lugazi", "Seeta", "Nakifuma"],
        "Jinja": ["Jinja City", "Bugembe", "Kakira"],
        "Mbarara": ["Mbarara City", "Nyamitanga", "Kakoba"],
        "Gulu": ["Gulu City", "Laroo", "Pece"],
        "Lira": ["Lira City", "Ojwina"],
        "Mbale": ["Mbale City", "Nkoma"],
        "Masaka": ["Masaka City", "Kimaanya"],
        "Arua": ["Arua City", "Oli"],
        "Fort Portal": ["Fort Portal City", "Kijura"],
        "Hoima": ["Hoima City", "Busiisi"],
        "Soroti": ["Soroti City", "Arapai"],
        "Entebbe": ["Entebbe Town", "Kitooro", "Nkumba"],
    }

    class Command(BaseCommand):
        help = "Seed Uganda districts and towns"
        def handle(self, *args, **options):
            for d_name, towns in DATA.items():
                d, _ = District.objects.get_or_create(name=d_name, defaults={"slug": slugify(d_name)})
                for t_name in towns:
                    Town.objects.get_or_create(district=d, slug=slugify(t_name), defaults={"name": t_name})
            self.stdout.write(self.style.SUCCESS("Uganda locations seeded. Run: python manage.py seed_uganda"))
'''))

# ---------- 2. CATEGORIES - Dynamic fields ----------
write(APPS / "categories" / "models.py", textwrap.dedent('''\
    from django.db import models

    class Category(models.Model):
        name = models.CharField(max_length=120)
        slug = models.SlugField(max_length=140, unique=True)
        parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
        description = models.TextField(blank=True)
        icon = models.CharField(max_length=60, blank=True)
        is_active = models.BooleanField(default=True)
        sort_order = models.PositiveIntegerField(default=0)
        class Meta:
            ordering = ["sort_order", "name"]
            verbose_name_plural = "categories"
        def __str__(self):
            return self.name
        def save(self, *args, **kwargs):
            if not self.slug:
                from django.utils.text import slugify
                base = slugify(self.name) or "category"
                slug = base; i = 2
                while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                    slug = f"{base}-{i}"; i += 1
                self.slug = slug
            super().save(*args, **kwargs)

    FIELD_TYPES = [
        ("text", "Text"), ("number", "Number"), ("decimal", "Decimal"),
        ("boolean", "Yes/No"), ("choice", "Choice list"), ("date", "Date"),
    ]

    class CategoryField(models.Model):
        """e.g. for Cars: Brand, Year, Mileage. For Phones: Storage, RAM"""
        category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="dynamic_fields")
        label = models.CharField(max_length=100)  # Brand
        key = models.SlugField(max_length=100)   # brand
        field_type = models.CharField(max_length=20, choices=FIELD_TYPES, default="text")
        choices = models.TextField(blank=True, help_text="For choice type, one per line: e.g. Toyota\\nHonda")
        is_required = models.BooleanField(default=False)
        sort_order = models.PositiveIntegerField(default=0)
        class Meta:
            ordering = ["sort_order", "label"]
            unique_together = ("category", "key")
        def __str__(self):
            return f"{self.category.name} - {self.label}"

    class CategoryFieldValue(models.Model):
        listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="field_values")
        field = models.ForeignKey(CategoryField, on_delete=models.CASCADE, related_name="values")
        value = models.TextField(blank=True)
        class Meta:
            unique_together = ("listing", "field")
        def __str__(self):
            return f"{self.field.label}: {self.value}"
'''))

write(APPS / "categories" / "admin.py", textwrap.dedent('''\
    from django.contrib import admin
    from .models import Category, CategoryField

    class CategoryFieldInline(admin.TabularInline):
        model = CategoryField
        extra = 1

    @admin.register(Category)
    class CategoryAdmin(admin.ModelAdmin):
        list_display = ("name", "parent", "is_active", "sort_order")
        list_filter = ("is_active", "parent")
        search_fields = ("name",)
        prepopulated_fields = {"slug": ("name",)}
        inlines = [CategoryFieldInline]

    @admin.register(CategoryField)
    class CategoryFieldAdmin(admin.ModelAdmin):
        list_display = ("label", "category", "field_type", "is_required")
        list_filter = ("field_type", "is_required", "category")
        search_fields = ("label", "key")
'''))

# ---------- 3. LISTINGS - Photos, Condition, Location, Expiry, Moderation ----------
write(APPS / "listings" / "models.py", textwrap.dedent('''\
    import secrets, string
    from django.conf import settings
    from django.db import models
    from django.utils import timezone
    from datetime import timedelta
    from apps.categories.models import Category

    def _gen_ref():
        alphabet = string.ascii_uppercase + string.digits
        return "ESK-" + "".join(secrets.choice(alphabet) for _ in range(6))

    class Listing(models.Model):
        TYPES = [("sale", "For sale"), ("rent", "For rent"), ("lease", "For lease"), ("hire", "For hire"), ("service", "Service offered"), ("opportunity", "Business opportunity")]
        STATUSES = [("draft", "Draft"), ("pending", "Pending approval"), ("published", "Published"), ("rejected", "Rejected"), ("expired", "Expired"), ("sold", "Sold / unavailable"), ("suspended", "Suspended")]
        CONDITIONS = [("new", "New"), ("like_new", "Like New"), ("used_good", "Used - Good"), ("used_fair", "Used - Fair"), ("refurbished", "Refurbished"), ("not_applicable", "Not Applicable")]

        public_reference = models.CharField(max_length=24, unique=True, blank=True)
        seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="marketplace_listings")
        category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="listings")
        listing_type = models.CharField(max_length=20, choices=TYPES)
        title = models.CharField(max_length=180)
        description = models.TextField()
        price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
        currency = models.CharField(max_length=3, default="UGX")
        negotiable = models.BooleanField(default=True)

        # Stage 3 - enhancements
        condition = models.CharField(max_length=20, choices=CONDITIONS, default="not_applicable")
        quantity = models.PositiveIntegerField(default=1)
        is_featured = models.BooleanField(default=False)
        views_count = models.PositiveIntegerField(default=0)
        expires_at = models.DateTimeField(null=True, blank=True)

        # Stage 3 - Uganda location (FK + free text kept for backward compat)
        district = models.ForeignKey("locations.District", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
        town = models.ForeignKey("locations.Town", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
        locality = models.ForeignKey("locations.Locality", on_delete=models.SET_NULL, null=True, blank=True, related_name="listings")
        location_text = models.CharField(max_length=180, blank=True)

        # Stage 3 - moderation
        status = models.CharField(max_length=20, choices=STATUSES, default="draft")
        review_notes = models.TextField(blank=True, help_text="Why rejected / suspended")
        reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_listings")
        reviewed_at = models.DateTimeField(null=True, blank=True)

        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["status", "-created_at"]), models.Index(fields=["category", "status"])]

        def __str__(self):
            return self.title

        @property
        def main_photo(self):
            p = self.photos.filter(is_primary=True).first() or self.photos.first()
            return p.image.url if p and p.image else None

        def save(self, *args, **kwargs):
            if not self.public_reference:
                ref = _gen_ref()
                while Listing.objects.filter(public_reference=ref).exists():
                    ref = _gen_ref()
                self.public_reference = ref
            if not self.expires_at and self.status == "published":
                self.expires_at = timezone.now() + timedelta(days=30)
            super().save(*args, **kwargs)

    class ListingImage(models.Model):
        listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="photos")
        image = models.ImageField(upload_to="listings/%Y/%m/")
        caption = models.CharField(max_length=180, blank=True)
        is_primary = models.BooleanField(default=False)
        sort_order = models.PositiveIntegerField(default=0)
        created_at = models.DateTimeField(auto_now_add=True)
        class Meta:
            ordering = ["sort_order", "id"]
        def __str__(self):
            return f"Photo for {self.listing.title}"
        def save(self, *args, **kwargs):
            super().save(*args, **kwargs)
            if self.is_primary:
                ListingImage.objects.filter(listing=self.listing).exclude(pk=self.pk).update(is_primary=False)
'''))

write(APPS / "listings" / "admin.py", textwrap.dedent('''\
    from django.contrib import admin
    from django.utils import timezone
    from .models import Listing, ListingImage

    class ListingImageInline(admin.TabularInline):
        model = ListingImage
        extra = 1

    @admin.register(Listing)
    class ListingAdmin(admin.ModelAdmin):
        list_display = ("public_reference", "title", "seller", "category", "price", "status", "district", "is_featured", "created_at")
        list_filter = ("status", "listing_type", "condition", "category", "district", "is_featured")
        search_fields = ("title", "public_reference", "description", "seller__email")
        autocomplete_fields = ("seller", "category", "district", "town", "locality", "reviewed_by")
        inlines = [ListingImageInline]
        readonly_fields = ("public_reference", "views_count", "created_at", "updated_at")
        actions = ["approve", "reject", "suspend"]
        fieldsets = (
            ("Basic", {"fields": ("title", "description", "seller", "category", "listing_type", "condition", "quantity")}),
            ("Price", {"fields": ("price", "currency", "negotiable")}),
            ("Location", {"fields": ("district", "town", "locality", "location_text")}),
            ("Photos & Display", {"fields": ("is_featured", "views_count", "expires_at")}),
            ("Moderation", {"fields": ("status", "review_notes", "reviewed_by", "reviewed_at", "public_reference", "created_at", "updated_at")}),
        )
        @admin.action(description="Approve selected (Publish)")
        def approve(self, request, queryset):
            queryset.update(status="published", reviewed_by=request.user, reviewed_at=timezone.now(), review_notes="")
        @admin.action(description="Reject selected")
        def reject(self, request, queryset):
            queryset.update(status="rejected", reviewed_by=request.user, reviewed_at=timezone.now())
        @admin.action(description="Suspend selected")
        def suspend(self, request, queryset):
            queryset.update(status="suspended", reviewed_by=request.user, reviewed_at=timezone.now())

    @admin.register(ListingImage)
    class ListingImageAdmin(admin.ModelAdmin):
        list_display = ("listing", "is_primary", "sort_order", "created_at")
        list_filter = ("is_primary",)
        autocomplete_fields = ("listing",)
'''))

# ---------- 4. ACCOUNTS - fix full_name if missing ----------
p = APPS / "accounts" / "models.py"
t = p.read_text(encoding="utf-8")
if "def full_name" in t and 'return f"{self.first_name}' not in t:
    t = t.replace("    @property\n    def full_name(self):", '    @property\n    def full_name(self):\n        return f"{self.first_name} {self.last_name}".strip()')
    p.write_text(t, encoding="utf-8")
    print("OK: fixed accounts full_name")
else:
    print("SKIP: accounts full_name already OK")

patch_settings()
print("\\nDONE Stage 3. Now run:")
print("  python manage.py makemigrations")
print("  python manage.py migrate")
print("  python manage.py seed_uganda")
print("  python manage.py runserver")