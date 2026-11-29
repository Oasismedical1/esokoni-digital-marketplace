from django.db import models

class Category(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    # Stage 7 governance
    allowed_listing_types = models.JSONField(default=list, blank=True,
                                             help_text='Empty = all. e.g. ["sale", "rent"]')
    is_prohibited = models.BooleanField(default=False, help_text="New adverts in this category are refused")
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
    ("multichoice", "Several choices"), ("measurement", "Measurement (number + unit)"),
    ("location", "Location (district)"),
]

class CategoryField(models.Model):
    """e.g. for Cars: Brand, Year, Mileage. For Phones: Storage, RAM"""
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="dynamic_fields")
    label = models.CharField(max_length=100)  # Brand
    key = models.SlugField(max_length=100)   # brand
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES, default="text")
    choices = models.TextField(blank=True, help_text="For choice type, one per line: e.g. Toyota\nHonda")
    is_required = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    # Stage 7 governance
    is_searchable = models.BooleanField(default=True, help_text="Words in this detail are found by the search box")
    is_filterable = models.BooleanField(default=True, help_text="Shown as a filter on the category page")
    unit = models.CharField(max_length=20, blank=True, help_text="For measurements, e.g. acres, km, kg")
    help_text = models.CharField(max_length=200, blank=True)
    min_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    max_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    max_length = models.PositiveIntegerField(null=True, blank=True)
    pattern = models.CharField(max_length=200, blank=True, help_text="Optional regular expression the text must match")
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
