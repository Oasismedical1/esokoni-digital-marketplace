from apps.accounts.models import UserProfile
from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.listings.models import Listing

from .models import BlockedUser, RecentlyViewed

API = "/api/v1"


class BuyerProfileTests(ESOKONITestCase):
    def test_buyer_profile_with_interests_and_notification_settings(self):
        user = self.login(make_user())
        cars, phones = make_category("Cars"), make_category("Phones")
        r = self.client.patch(f"{API}/buyers/me/", {
            "first_name": "Akello", "preferred_categories": [cars.id, phones.id],
            "notifications": {"saved_searches": False}}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["first_name"], "Akello")
        self.assertEqual(sorted(c["name"] for c in r.data["preferred_categories"]), ["Cars", "Phones"])
        self.assertFalse(r.data["notifications"]["saved_searches"])
        self.assertTrue(r.data["notifications"]["messages"])
        self.assertEqual(UserProfile.objects.get(user=user).preferred_categories.count(), 2)

    def test_change_password(self):
        user = self.login(make_user(password="Old-Pass!234"))
        url = f"{API}/auth/change-password/"
        r = self.client.post(url, {"old_password": "wrong", "new_password": "N3w-Pass!789", "new_password_confirm": "N3w-Pass!789"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post(url, {"old_password": "Old-Pass!234", "new_password": "N3w-Pass!789", "new_password_confirm": "nope"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post(url, {"old_password": "Old-Pass!234", "new_password": "N3w-Pass!789", "new_password_confirm": "N3w-Pass!789"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("access", r.data)
        user.refresh_from_db()
        self.assertTrue(user.check_password("N3w-Pass!789"))


class RecentlyViewedTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.buyer = self.login(make_user())
        seller = make_user()
        cat = make_category()
        self.a = make_listing(seller, cat, status="published", title="Toyota Premio for sale")
        self.b = make_listing(seller, cat, status="published", title="Honda Fit for sale")

    def test_history_recorded_listed_and_cleared(self):
        self.client.get(f"{API}/listings/{self.a.public_reference}/")
        self.client.get(f"{API}/listings/{self.b.public_reference}/")
        self.client.get(f"{API}/listings/{self.a.public_reference}/")  # viewed again -> moves to top
        r = self.client.get(f"{API}/buyers/recently-viewed/")
        self.assertEqual([x["public_reference"] for x in r.data], [self.a.public_reference, self.b.public_reference])
        self.client.delete(f"{API}/buyers/recently-viewed/{self.a.public_reference}/")
        self.assertEqual(len(self.client.get(f"{API}/buyers/recently-viewed/").data), 1)
        self.client.delete(f"{API}/buyers/recently-viewed/")
        self.assertEqual(RecentlyViewed.objects.count(), 0)

    def test_sold_adverts_drop_out_of_history(self):
        self.client.get(f"{API}/listings/{self.a.public_reference}/")
        Listing.objects.filter(pk=self.a.pk).update(status="sold")
        self.assertEqual(self.client.get(f"{API}/buyers/recently-viewed/").data, [])

    def test_guests_not_recorded(self):
        self.logout()
        self.client.get(f"{API}/listings/{self.a.public_reference}/")
        self.assertEqual(RecentlyViewed.objects.count(), 0)


class BlockingTests(ESOKONITestCase):
    def test_block_and_unblock(self):
        me = self.login(make_user())
        other = make_user()
        self.assertEqual(self.client.post(f"{API}/buyers/blocked/", {"user_id": me.id}).status_code, 400)
        self.assertEqual(self.client.post(f"{API}/buyers/blocked/", {"user_id": other.id}).status_code, 201)
        self.assertEqual([b["user_id"] for b in self.client.get(f"{API}/buyers/blocked/").data], [other.id])
        self.assertEqual(self.client.delete(f"{API}/buyers/blocked/{other.id}/").status_code, 204)
        self.assertFalse(BlockedUser.objects.exists())
