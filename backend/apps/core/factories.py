"""Shared helpers for ESOKONI tests."""
import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.categories.models import Category, CategoryField
from apps.locations.models import District, Town, Locality

User = get_user_model()
_counter = {"n": 0}


def _next():
    _counter["n"] += 1
    return _counter["n"]


def make_user(email=None, password="Str0ng-Pass!23", **extra):
    n = _next()
    extra.setdefault("first_name", f"User{n}")
    extra.setdefault("last_name", "Test")
    extra.setdefault("phone_number", "0772123456")
    return User.objects.create_user(email=email or f"user{n}@example.com", password=password, **extra)


def make_staff(**extra):
    """A full (super) administrator. Use make_admin(role_codes) for limited staff."""
    extra.setdefault("is_staff", True)
    extra.setdefault("is_superuser", True)
    return make_user(**extra)


def make_admin(*role_codes, **extra):
    """Staff member holding only the given administrator roles (default roles are created if missing)."""
    from apps.administration.models import AdminProfile, AdminRole
    from apps.administration.permissions import DEFAULT_ROLES
    extra.setdefault("is_staff", True)
    user = make_user(**extra)
    profile = AdminProfile.objects.create(user=user)
    for code in role_codes:
        name, perms = DEFAULT_ROLES[code]
        role, _ = AdminRole.objects.get_or_create(code=code, defaults={"name": name, "permissions": perms})
        profile.roles.add(role)
    return user


def make_category(name=None, parent=None, **extra):
    n = _next()
    return Category.objects.create(name=name or f"Category {n}", slug=f"cat-{n}", parent=parent, **extra)


def make_field(category, key, field_type="text", required=False, choices="", label=None):
    return CategoryField.objects.create(category=category, key=key, label=label or key.title(),
                                        field_type=field_type, is_required=required, choices=choices)


def make_places():
    n = _next()
    d = District.objects.create(name=f"Soroti {n}", slug=f"soroti-{n}")
    t = Town.objects.create(district=d, name=f"Soroti City {n}", slug=f"soroti-city-{n}")
    loc = Locality.objects.create(town=t, name=f"Amen {n}", slug=f"amen-{n}")
    return d, t, loc


def image_file(name="photo.jpg", size=(800, 600), color=(200, 30, 30), fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    ctype = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[fmt]
    return SimpleUploadedFile(name, buf.getvalue(), content_type=ctype)


def make_listing(seller, category, status="draft", with_photo=False, **extra):
    from apps.listings.models import Listing, ListingImage
    from django.core.files.base import ContentFile
    defaults = dict(listing_type="sale", title="Toyota Premio 2008 clean",
                    description="Well kept car, one owner, all papers available.", price=25000000)
    defaults.update(extra)
    listing = Listing.objects.create(seller=seller, category=category, status=status, **defaults)
    if with_photo:
        buf = io.BytesIO()
        Image.new("RGB", (50, 50), (0, 0, 255)).save(buf, format="JPEG")
        p = ListingImage(listing=listing, is_primary=True)
        p.image.save(f"t{listing.pk}.jpg", ContentFile(buf.getvalue()), save=True)
    return listing


class ESOKONITestCase(APITestCase):
    """Uses a throw-away media folder and a clean throttle cache per test."""

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp(prefix="esokoni-test-media-")
        cls._media_override = override_settings(MEDIA_ROOT=cls._media + "/public",
                                                PRIVATE_MEDIA_ROOT=cls._media + "/private")
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)

    def setUp(self):
        cache.clear()
        super().setUp()

    def login(self, user):
        self.client.force_authenticate(user=user)
        return user

    def logout(self):
        self.client.force_authenticate(user=None)
