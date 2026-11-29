from django.core.files.base import ContentFile

from apps.core.factories import (ESOKONITestCase, image_file, make_admin, make_category, make_listing, make_staff,
                                 make_user)
from apps.listings.models import Listing
from apps.notifications.models import Notification

from ..models import ListingAppeal, ListingFlag, ProhibitedTerm

API = "/api/v1"


class AutoCheckTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.cat = make_category()

    def submit(self, listing):
        return self.client.post(f"{API}/my/listings/{listing.public_reference}/submit/")

    def test_blocked_term_refused(self):
        ProhibitedTerm.objects.create(term="ivory", action="block", reason="protected wildlife")
        l = make_listing(self.seller, self.cat, with_photo=True, title="Ivory carvings for sale")
        r = self.submit(l)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["code"], "prohibited")

    def test_flag_term_and_duplicate_title(self):
        ProhibitedTerm.objects.create(term="replica", action="flag")
        make_listing(self.seller, self.cat, status="published", title="Replica Rolex watch")
        l = make_listing(self.seller, self.cat, with_photo=True, title="Replica Rolex watch")
        self.assertEqual(self.submit(l).status_code, 200)
        kinds = set(ListingFlag.objects.filter(listing=l).values_list("kind", flat=True))
        self.assertEqual(kinds, {"prohibited_term", "duplicate_title"})

    def test_same_photo_used_by_another_seller_is_flagged(self):
        other = make_user()
        original = make_listing(other, self.cat, status="published")
        self.login(other)
        self.client.post(f"{API}/my/listings/{original.public_reference}/photos/", {"image": image_file(color=(10, 200, 30))},
                         format="multipart")
        copy = make_listing(self.seller, self.cat)
        self.login(self.seller)
        self.client.post(f"{API}/my/listings/{copy.public_reference}/photos/", {"image": image_file(color=(10, 200, 30))},
                         format="multipart")
        self.assertEqual(self.submit(copy).status_code, 200)
        f = ListingFlag.objects.get(listing=copy, kind="duplicate_photo")
        self.assertEqual(f.related_listing, original)


class QueueAndAppealTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user()
        self.listing = make_listing(self.seller, make_category(), status="pending", with_photo=True)
        self.mod = make_admin("listing_moderator")

    def test_reject_needs_listed_reason_and_seller_appeals(self):
        self.login(self.mod)
        url = f"{API}/admin/listings/{self.listing.public_reference}/reject/"
        self.assertEqual(self.client.post(url, {"reason_code": "because"}).status_code, 400)
        r = self.client.post(url, {"reason_code": "wrong_category", "note": "This is a phone, not a car"})
        self.assertEqual(r.status_code, 200)
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.review_notes.startswith("Incorrect category"))

        self.login(self.seller)
        appeal_url = f"{API}/my/listings/{self.listing.public_reference}/appeal/"
        self.assertEqual(self.client.post(appeal_url, {"message": "short"}).status_code, 400)
        r = self.client.post(appeal_url, {"message": "It is a car phone holder, so Vehicles is right."})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.post(appeal_url, {"message": "Again please, it is correct."}).status_code, 400)

        self.login(self.mod)
        appeal_id = self.client.get(f"{API}/admin/appeals/").data["results"][0]["id"]
        r = self.client.post(f"{API}/admin/appeals/{appeal_id}/decide/", {"accept": "true", "note": "Fair point"})
        self.assertEqual(r.status_code, 200, r.data)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "pending")  # back in the queue for re-review
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Appeal accepted").exists())

    def test_suspended_appeal_accepted_reinstates(self):
        self.listing.status = "published"
        self.listing.save()
        self.login(self.mod)
        self.client.post(f"{API}/admin/listings/{self.listing.public_reference}/suspend/", {"note": "Reported"})
        self.login(self.seller)
        self.client.post(f"{API}/my/listings/{self.listing.public_reference}/appeal/",
                         {"message": "I can show the receipt for this item."})
        appeal = ListingAppeal.objects.get()
        self.login(self.mod)
        self.client.post(f"{API}/admin/appeals/{appeal.id}/decide/", {"accept": "true", "note": "Receipt checked"})
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "published")

    def test_bulk_needs_bulk_permission(self):
        other = make_listing(self.seller, make_category(), status="pending", with_photo=True)
        body = {"action": "approve", "references": [self.listing.public_reference, other.public_reference]}
        self.login(self.mod)  # moderators do not have bulk rights by default
        self.assertEqual(self.client.post(f"{API}/admin/listings/bulk/", body, format="json").status_code, 403)
        self.login(make_admin("operations_admin"))
        r = self.client.post(f"{API}/admin/listings/bulk/", body, format="json")
        self.assertEqual(sorted(r.data["done"]), sorted(body["references"]))
        self.assertEqual(Listing.objects.filter(status="published").count(), 2)

    def test_flagged_filter(self):
        ListingFlag.objects.create(listing=self.listing, kind="burst", detail="x")
        self.login(self.mod)
        r = self.client.get(f"{API}/admin/listings/", {"status": "flagged"})
        self.assertEqual([x["public_reference"] for x in r.data["results"]], [self.listing.public_reference])
        detail = self.client.get(f"{API}/admin/listings/{self.listing.public_reference}/").data
        self.assertEqual(detail["flags"][0]["kind"], "burst")
