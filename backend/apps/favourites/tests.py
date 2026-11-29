from datetime import timedelta

from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.listings.models import Listing
from apps.notifications.models import Notification

from .alerts import run_saved_search_alerts
from .models import Favourite, SavedSearch

API = "/api/v1"


class FavouriteTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login(make_user())
        self.listing = make_listing(make_user(), make_category(), status="published")
        self.url = f"{API}/listings/{self.listing.public_reference}/favourite/"

    def test_save_list_and_remove(self):
        self.assertEqual(self.client.post(self.url).status_code, 201)
        self.assertEqual(self.client.post(self.url).status_code, 201)  # idempotent
        self.assertEqual(Favourite.objects.count(), 1)
        r = self.client.get(f"{API}/favourites/")
        self.assertEqual(r.data["results"][0]["listing"]["public_reference"], self.listing.public_reference)
        self.assertTrue(r.data["results"][0]["available"])
        self.assertEqual(self.client.get(f"{API}/favourites/ids/").data, [self.listing.public_reference])
        self.assertEqual(self.client.delete(self.url).data, {"saved": False})
        self.assertEqual(Favourite.objects.count(), 0)

    def test_sold_listing_shows_unavailable(self):
        self.client.post(self.url)
        Listing.objects.filter(pk=self.listing.pk).update(status="sold")
        r = self.client.get(f"{API}/favourites/")
        self.assertFalse(r.data["results"][0]["available"])

    def test_requires_login(self):
        self.logout()
        self.assertEqual(self.client.post(self.url).status_code, 401)


class SavedSearchTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login(make_user())
        self.cat = make_category()

    def test_create_cleans_params_and_runs_results(self):
        make_listing(make_user(), self.cat, status="published", title="Toyota Premio for sale")
        r = self.client.post(f"{API}/saved-searches/", {"name": "Toyota", "params": {"q": "toyota", "bogus": "x"}}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["params"], {"q": "toyota"})
        r = self.client.get(f"{API}/saved-searches/{r.data['id']}/results/")
        self.assertEqual(r.data["count"], 1)

    def test_empty_params_rejected(self):
        r = self.client.post(f"{API}/saved-searches/", {"name": "x", "params": {}}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_alert_for_new_matches_only(self):
        s = SavedSearch.objects.create(user=self.user, name="Toyota", params={"q": "toyota"},
                                       last_checked_at=timezone.now() - timedelta(hours=1))
        make_listing(make_user(), self.cat, status="published", title="Toyota Premio for sale")
        make_listing(make_user(), self.cat, status="published", title="Honda Fit for sale")
        self.assertEqual(run_saved_search_alerts(), 1)
        n = Notification.objects.get(user=self.user, kind="saved_search_match")
        self.assertIn("1 new", n.title)
        self.assertEqual(run_saved_search_alerts(), 0)  # nothing new since last check
