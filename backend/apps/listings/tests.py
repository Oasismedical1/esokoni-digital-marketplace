from datetime import timedelta

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.businesses.models import Business, BusinessMembership, BusinessStatus, MembershipRole
from apps.categories.models import CategoryFieldValue
from apps.core.factories import (
    ESOKONITestCase, image_file, make_category, make_field, make_listing, make_places, make_staff, make_user,
)
from apps.notifications.models import Notification

from . import services
from .models import Listing, ModerationLog

API = "/api/v1"


class CreateListingTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.vehicles = make_category("Vehicles")
        self.cars = make_category("Cars", parent=self.vehicles)
        make_field(self.vehicles, "make", "choice", required=True, choices="Toyota\nHonda")
        make_field(self.cars, "year", "number", required=True)
        make_field(self.cars, "mileage", "decimal")
        self.district, self.town, self.locality = make_places()

    def payload(self, **extra):
        data = {"category": self.cars.id, "listing_type": "sale", "title": "Toyota Premio 2008",
                "description": "Clean car, one owner, papers ready for transfer.", "price": "25000000",
                "district": self.district.id, "town": self.town.id,
                "attributes": {"make": "toyota", "year": "2008", "mileage": "120,500.5"}}
        data.update(extra)
        return data

    def test_create_draft_with_attributes(self):
        r = self.client.post(f"{API}/my/listings/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["status"], "draft")
        self.assertTrue(r.data["public_reference"].startswith("ESK-"))
        self.assertEqual(r.data["attributes"], {"make": "Toyota", "year": "2008", "mileage": "120500.5"})
        listing = Listing.objects.get(public_reference=r.data["public_reference"])
        self.assertEqual(listing.seller, self.seller)
        self.assertEqual(listing.created_by, self.seller)

    def test_parent_category_fields_are_inherited(self):
        r = self.client.get(f"{API}/categories/{self.cars.slug}/")
        self.assertEqual(r.status_code, 200)
        keys = [f["key"] for f in r.data["fields_schema"]]
        self.assertEqual(sorted(keys), ["make", "mileage", "year"])
        make = next(f for f in r.data["fields_schema"] if f["key"] == "make")
        self.assertEqual(make["options"], ["Toyota", "Honda"])

    def test_bad_attribute_values_rejected(self):
        r = self.client.post(f"{API}/my/listings/", self.payload(attributes={"make": "Benz", "year": "old"}), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("make", r.data["attributes"])
        self.assertIn("year", r.data["attributes"])

    def test_unknown_attribute_rejected(self):
        r = self.client.post(f"{API}/my/listings/", self.payload(attributes={"colour": "red"}), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("colour", r.data["attributes"])

    def test_town_must_be_in_district(self):
        other_d, other_t, _ = make_places()
        r = self.client.post(f"{API}/my/listings/", self.payload(town=other_t.id), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("town", r.data)

    def test_locality_fills_town_and_district(self):
        r = self.client.post(f"{API}/my/listings/", self.payload(district=None, town=None, locality=self.locality.id), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        listing = Listing.objects.get(public_reference=r.data["public_reference"])
        self.assertEqual(listing.town, self.town)
        self.assertEqual(listing.district, self.district)

    def test_short_title_and_negative_price_rejected(self):
        r = self.client.post(f"{API}/my/listings/", self.payload(title="abc", price="-5"), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("title", r.data)
        self.assertIn("price", r.data)

    def test_anonymous_cannot_create(self):
        self.logout()
        r = self.client.post(f"{API}/my/listings/", self.payload(), format="json")
        self.assertEqual(r.status_code, 401)

    def test_cannot_post_for_business_you_do_not_manage(self):
        owner = make_user()
        b = Business.objects.create(name="Other Motors", owner=owner, status=BusinessStatus.VERIFIED)
        r = self.client.post(f"{API}/my/listings/", self.payload(business=b.id), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("business", r.data)

    def test_listing_manager_can_post_and_edit_for_business(self):
        owner = make_user()
        b = Business.objects.create(name="Soroti Motors", owner=owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=b, user=self.seller, role=MembershipRole.LISTING_MANAGER)
        r = self.client.post(f"{API}/my/listings/", self.payload(business=b.id), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        ref = r.data["public_reference"]
        # the owner also sees and can edit it
        self.login(owner)
        r = self.client.get(f"{API}/my/listings/")
        self.assertIn(ref, [x["public_reference"] for x in r.data["results"]])
        r = self.client.patch(f"{API}/my/listings/{ref}/", {"price": "24000000"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)


class PhotoTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.cat = make_category()
        self.listing = make_listing(self.seller, self.cat)
        self.url = f"{API}/my/listings/{self.listing.public_reference}/photos/"

    def test_upload_compresses_and_makes_thumbnail(self):
        r = self.client.post(self.url, {"image": image_file(size=(3000, 2000))}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["is_primary"])
        photo = self.listing.photos.get()
        from PIL import Image
        with Image.open(photo.image.path) as im:
            self.assertLessEqual(max(im.size), 1600)
            self.assertEqual(im.format, "JPEG")
        with Image.open(photo.thumbnail.path) as im:
            self.assertLessEqual(max(im.size), 400)

    def test_png_accepted_and_converted(self):
        r = self.client.post(self.url, {"image": image_file("x.png", fmt="PNG")}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)

    def test_non_image_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")
        r = self.client.post(self.url, {"image": bad}, format="multipart")
        self.assertEqual(r.status_code, 400)

    @override_settings(ESOKONI_MAX_PHOTOS_PER_LISTING=2)
    def test_photo_limit(self):
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, {"image": image_file()}, format="multipart").status_code, 201)
        r = self.client.post(self.url, {"image": image_file()}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_second_photo_can_become_primary_and_delete_promotes_next(self):
        self.client.post(self.url, {"image": image_file()}, format="multipart")
        r2 = self.client.post(self.url, {"image": image_file()}, format="multipart")
        second = r2.data["id"]
        r = self.client.post(f"{self.url}{second}/primary/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.listing.photos.get(pk=second).is_primary)
        self.assertEqual(self.client.delete(f"{self.url}{second}/").status_code, 204)
        self.assertTrue(self.listing.photos.get().is_primary)

    def test_other_user_cannot_upload(self):
        self.login(make_user())
        r = self.client.post(self.url, {"image": image_file()}, format="multipart")
        self.assertEqual(r.status_code, 404)


class LifecycleTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.staff = make_staff()
        self.cat = make_category()
        self.listing = make_listing(self.seller, self.cat, with_photo=True)
        self.ref = self.listing.public_reference

    def submit(self):
        return self.client.post(f"{API}/my/listings/{self.ref}/submit/")

    def test_submit_requires_photo(self):
        bare = make_listing(self.seller, self.cat)
        r = self.client.post(f"{API}/my/listings/{bare.public_reference}/submit/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("photo", r.data["detail"])

    def test_submit_requires_required_attributes(self):
        make_field(self.cat, "year", "number", required=True, label="Year")
        r = self.submit()
        self.assertEqual(r.status_code, 400)
        self.assertIn("Year", r.data["detail"])

    def test_submit_approve_publish_flow(self):
        r = self.submit()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "pending")
        # not public yet
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/{self.ref}/").status_code, 404)
        # staff approves
        self.login(self.staff)
        r = self.client.post(f"{API}/moderation/listings/{self.ref}/approve/")
        self.assertEqual(r.status_code, 200, r.data)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "published")
        self.assertIsNotNone(self.listing.published_at)
        self.assertGreater(self.listing.expires_at, timezone.now() + timedelta(days=29))
        self.assertTrue(Notification.objects.filter(user=self.seller, kind="listing_approved").exists())
        self.assertEqual(list(ModerationLog.objects.filter(listing=self.listing).order_by("id").values_list("action", flat=True)),
                         ["submit", "approve"])
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/{self.ref}/").status_code, 200)

    def test_reject_needs_reason_and_seller_can_resubmit(self):
        self.submit()
        self.login(self.staff)
        r = self.client.post(f"{API}/moderation/listings/{self.ref}/reject/")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(f"{API}/moderation/listings/{self.ref}/reject/", {"reason": "Photo is blurry"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "rejected")
        self.login(self.seller)
        r = self.client.get(f"{API}/my/listings/{self.ref}/")
        self.assertEqual(r.data["review_notes"], "Photo is blurry")
        self.assertEqual(self.submit().data["status"], "pending")

    def test_non_staff_cannot_moderate(self):
        self.submit()
        r = self.client.post(f"{API}/moderation/listings/{self.ref}/approve/")
        self.assertEqual(r.status_code, 403)
        r = self.client.get(f"{API}/moderation/listings/")
        self.assertEqual(r.status_code, 403)

    def test_moderation_queue_lists_pending(self):
        self.submit()
        self.login(self.staff)
        r = self.client.get(f"{API}/moderation/listings/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["public_reference"] for x in r.data["results"]], [self.ref])
        self.assertIn("history", r.data["results"][0])

    def test_material_edit_on_live_listing_goes_back_to_review(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        r = self.client.patch(f"{API}/my/listings/{self.ref}/", {"price": "20000000"}, format="json")
        self.assertEqual(r.data["status"], "published")  # price change stays live
        r = self.client.patch(f"{API}/my/listings/{self.ref}/", {"title": "Toyota Premio 2009 new title"}, format="json")
        self.assertEqual(r.data["status"], "pending")

    def test_mark_sold_and_archive(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        r = self.client.post(f"{API}/my/listings/{self.ref}/mark-sold/")
        self.assertEqual(r.data["status"], "sold")
        self.assertIsNotNone(r.data["sold_at"])
        r = self.client.post(f"{API}/my/listings/{self.ref}/archive/")
        self.assertEqual(r.data["status"], "archived")

    def test_unpublish_returns_to_draft(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        r = self.client.post(f"{API}/my/listings/{self.ref}/unpublish/")
        self.assertEqual(r.data["status"], "draft")

    def test_delete_only_drafts(self):
        services.submit(self.listing, self.seller)
        self.assertEqual(self.client.delete(f"{API}/my/listings/{self.ref}/").status_code, 400)
        draft = make_listing(self.seller, self.cat)
        self.assertEqual(self.client.delete(f"{API}/my/listings/{draft.public_reference}/").status_code, 204)

    def test_expiry_reminder_and_expire_command(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        Listing.objects.filter(pk=self.listing.pk).update(expires_at=timezone.now() + timedelta(days=2))
        call_command("expire_listings")
        self.assertTrue(Notification.objects.filter(user=self.seller, kind="listing_expiring").exists())
        call_command("expire_listings")  # reminder only once
        self.assertEqual(Notification.objects.filter(user=self.seller, kind="listing_expiring").count(), 1)
        Listing.objects.filter(pk=self.listing.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        call_command("expire_listings")
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "expired")

    def test_expired_but_not_yet_processed_is_hidden(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        Listing.objects.filter(pk=self.listing.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/{self.ref}/").status_code, 404)

    def test_renew_expired_listing(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        Listing.objects.filter(pk=self.listing.pk).update(status="expired", expires_at=timezone.now() - timedelta(days=1))
        r = self.client.post(f"{API}/my/listings/{self.ref}/renew/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "published")
        self.listing.refresh_from_db()
        self.assertGreater(self.listing.expires_at, timezone.now() + timedelta(days=29))

    def test_renew_too_early_refused(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        r = self.client.post(f"{API}/my/listings/{self.ref}/renew/")
        self.assertEqual(r.status_code, 400)

    def test_suspended_listing_cannot_be_edited(self):
        services.submit(self.listing, self.seller)
        services.approve(self.listing, self.staff)
        services.suspend(self.listing, self.staff, "Reported as fraud")
        r = self.client.patch(f"{API}/my/listings/{self.ref}/", {"price": "1"}, format="json")
        self.assertEqual(r.status_code, 400)

    @override_settings(ESOKONI_AUTO_APPROVE=True)
    def test_auto_approve_setting(self):
        r = self.submit()
        self.assertEqual(r.data["status"], "published")

    def test_summary_counts(self):
        make_listing(self.seller, self.cat, status="published")
        r = self.client.get(f"{API}/my/listings/summary/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["by_status"]["draft"], 1)
        self.assertEqual(r.data["by_status"]["published"], 1)
        self.assertEqual(r.data["total"], 2)


class PublicSearchTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user()
        self.vehicles = make_category("Vehicles")
        self.cars = make_category("Cars", parent=self.vehicles)
        self.phones = make_category("Phones")
        self.brand = make_field(self.cars, "brand", "choice", choices="Toyota\nHonda")
        self.soroti, self.town, _ = make_places()
        self.mbale, _, _ = make_places()
        self.car = make_listing(self.seller, self.cars, status="published", title="Toyota Premio for sale",
                                price=25000000, district=self.soroti, town=self.town)
        CategoryFieldValue.objects.create(listing=self.car, field=self.brand, value="Toyota")
        self.car2 = make_listing(self.seller, self.cars, status="published", title="Honda Fit good condition",
                                 price=15000000, district=self.mbale)
        CategoryFieldValue.objects.create(listing=self.car2, field=self.brand, value="Honda")
        self.phone = make_listing(self.seller, self.phones, status="published", title="Samsung A14 phone",
                                  price=450000, listing_type="sale", negotiable=False)
        self.draft = make_listing(self.seller, self.cars, status="draft", title="Hidden Toyota draft")

    def refs(self, **params):
        r = self.client.get(f"{API}/listings/", params)
        self.assertEqual(r.status_code, 200)
        return [x["public_reference"] for x in r.data["results"]]

    def test_only_live_listings_public(self):
        refs = self.refs()
        self.assertEqual(len(refs), 3)
        self.assertNotIn(self.draft.public_reference, refs)

    def test_keyword_search(self):
        self.assertEqual(self.refs(q="toyota"), [self.car.public_reference])
        self.assertEqual(self.refs(q=self.phone.public_reference), [self.phone.public_reference])

    def test_parent_category_includes_children(self):
        self.assertEqual(set(self.refs(category=self.vehicles.slug)), {self.car.public_reference, self.car2.public_reference})

    def test_district_and_price_filters(self):
        self.assertEqual(self.refs(district=self.soroti.slug), [self.car.public_reference])
        self.assertEqual(self.refs(district=str(self.mbale.id)), [self.car2.public_reference])
        self.assertEqual(set(self.refs(min_price="1000000", max_price="20,000,000")), {self.car2.public_reference})

    def test_attribute_filter(self):
        self.assertEqual(self.refs(attr_brand="honda"), [self.car2.public_reference])

    def test_negotiable_filter_and_price_ordering(self):
        self.assertEqual(self.refs(negotiable="false"), [self.phone.public_reference])
        self.assertEqual(self.refs(ordering="price_asc")[0], self.phone.public_reference)
        self.assertEqual(self.refs(ordering="price_desc")[0], self.car.public_reference)

    def test_detail_counts_views_and_hides_phone(self):
        r = self.client.get(f"{API}/listings/{self.car.public_reference}/")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("phone", str(r.data["seller"]).lower().replace("phone_verified", ""))
        self.assertEqual(r.data["specifications"][0]["value"], "Toyota")
        self.car.refresh_from_db()
        self.assertEqual(self.car.views_count, 1)

    def test_owner_view_not_counted(self):
        self.login(self.seller)
        self.client.get(f"{API}/listings/{self.car.public_reference}/")
        self.car.refresh_from_db()
        self.assertEqual(self.car.views_count, 0)

    def test_contact_requires_login_and_builds_whatsapp_link(self):
        url = f"{API}/listings/{self.car.public_reference}/contact/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.login(make_user())
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["whatsapp"], "256772123456")
        self.assertTrue(r.data["whatsapp_url"].startswith("https://wa.me/256772123456?text="))

    def test_related_same_category(self):
        r = self.client.get(f"{API}/listings/{self.car.public_reference}/related/")
        self.assertEqual([x["public_reference"] for x in r.data], [self.car2.public_reference])

    def test_property_disclaimer(self):
        land = make_category("Land and plots")
        land.slug = "land-and-plots"
        land.save()
        plot = make_listing(self.seller, land, status="published", title="Plot in Soroti city")
        r = self.client.get(f"{API}/listings/{plot.public_reference}/")
        self.assertIn("ownership", r.data["disclaimer"])
