"""Content the website shows that staff edit (Stage 9 preparation): homepage banners and
notices, and information pages (About, How it works, Safety tips, Help ...).
Terms and Privacy stay in Stage 7 policies (versioned, with consent)."""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class BannerQuerySet(models.QuerySet):
    def showing(self, now=None):
        now = now or timezone.now()
        return (self.filter(is_active=True)
                .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
                .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now)))


class Banner(models.Model):
    PLACEMENTS = [("home_hero", "Homepage - top slider"), ("home_middle", "Homepage - middle"),
                  ("category_top", "Top of a category page"), ("search_top", "Top of search results"),
                  ("site_notice", "Thin notice bar on every page (text only)")]
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=240, blank=True)
    image = models.ImageField(upload_to="content/banners/%Y/%m/", blank=True)
    mobile_image = models.ImageField(upload_to="content/banners/%Y/%m/", blank=True,
                                     help_text="Optional narrower picture for phones")
    link = models.CharField(max_length=300, blank=True, help_text="/categories/land or a full https:// address")
    button_label = models.CharField(max_length=40, blank=True)
    placement = models.CharField(max_length=20, choices=PLACEMENTS, default="home_hero", db_index=True)
    category = models.ForeignKey("categories.Category", on_delete=models.CASCADE, null=True, blank=True,
                                 related_name="banners", help_text="Only for category_top")
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = BannerQuerySet.as_manager()

    class Meta:
        ordering = ["placement", "sort_order", "-id"]

    def __str__(self):
        return f"{self.get_placement_display()}: {self.title}"


class Page(models.Model):
    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=150)
    summary = models.CharField(max_length=300, blank=True, help_text="Used for search engines and link previews")
    body = models.TextField(help_text="Markdown: # Heading, **bold**, - list items, [link](https://...)")
    is_published = models.BooleanField(default=True)
    show_in_footer = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title
