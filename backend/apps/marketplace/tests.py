from datetime import timedelta

from django.utils import timezone

from apps.categories.models import CategoryFieldValue
from apps.core.factories import ESOKONITestCase, make_category, make_field, make_listing, make_places, make_user
from apps.listings.models import Listing

API = "/api/v1"


class SearchTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.vehicles = make_category("Vehicles")
        self.cars = make_category("Cars", parent=self.vehicles)
        self.livestock = make_category("Livestock")
        self.make = make_field(self.cars, "make", "choice", choices="Toyota\nHonda")
        self.year = make_field(self.cars, "year", "number")
        self.soroti, _, _ = make_places()
        self.soroti.name = "Soroti"; self.soroti.save()
        seller = make_user(first_name="Okello")
        self.premio = make_listing(seller, self.cars, status="published", title="Premio clean car",
                                   description="Well kept, low mileage, one owner.", district=self.soroti)
        CategoryFieldValue.objects.create(listing=self.premio, field=self.make, value="Toyota")
        CategoryFieldValue.objects.create(listing=self.premio, field=self.year, value="2015")
        self.old = make_listing(seller, self.cars, status="published", title="Premio for parts",
                                description="Engine knocks, good body, sell as is.")
        CategoryFieldValue.objects.create(listing=self.old, field=self.make, value="Toyota")
        CategoryFieldValue.objects.create(listing=self.old, field=self.year, value="2004")
        self.cow = make_listing(seller, self.livestock, status="published", title="Dairy cow Friesian",
                                description="Gives 15 litres a day, calm animal.", price_type="on_request")

    def refs(self, **params):
        r = self.client.get(f"{API}/marketplace/search/", params)
        self.assertEqual(r.status_code, 200)
        return [x["public_reference"] for x in r.data["results"]]

    def test_natural_search_uses_details_and_location(self):
        self.assertEqual(self.refs(q="Toyota Premio 2015 Soroti"), [self.premio.public_reference])

    def test_stopwords_and_plurals(self):
        self.assertEqual(self.refs(q="dairy cows for sale"), [self.cow.public_reference])

    def test_search_by_category_and_seller_name(self):
        self.assertEqual(set(self.refs(q="cars")), {self.premio.public_reference, self.old.public_reference})
        self.assertEqual(len(self.refs(q="okello")), 3)

    def test_number_detail_range(self):
        self.assertEqual(self.refs(category=self.vehicles.slug, attr_year_min="2010"), [self.premio.public_reference])
        self.assertEqual(self.refs(attr_year_max="2010"), [self.old.public_reference])

    def test_relevance_puts_title_matches_first(self):
        r = self.refs(q="premio clean")
        self.assertEqual(r[0], self.premio.public_reference)

    def test_posted_and_price_type_filters(self):
        Listing.objects.filter(pk=self.old.pk).update(published_at=timezone.now() - timedelta(days=20))
        self.assertNotIn(self.old.public_reference, self.refs(posted="7d"))
        self.assertEqual(self.refs(price_type="on_request"), [self.cow.public_reference])

    def test_price_label(self):
        r = self.client.get(f"{API}/listings/{self.cow.public_reference}/")
        self.assertEqual(r.data["price_label"], "Price on request")
        self.assertIsNone(r.data["price"])

    def test_category_filters_endpoint(self):
        r = self.client.get(f"{API}/marketplace/categories/{self.cars.slug}/filters/")
        self.assertEqual(r.status_code, 200)
        make_opts = next(d for d in r.data["details"] if d["key"] == "make")["options"]
        self.assertEqual({o["value"]: o["count"] for o in make_opts}, {"Toyota": 2, "Honda": 0})
        year = next(d for d in r.data["details"] if d["key"] == "year")
        self.assertEqual(year["params"], ["attr_year_min", "attr_year_max"])

    def test_similar_adverts_prefer_matching_details(self):
        third = make_listing(make_user(), self.cars, status="published", title="Honda Fit")
        CategoryFieldValue.objects.create(listing=third, field=self.make, value="Honda")
        r = self.client.get(f"{API}/listings/{self.premio.public_reference}/related/")
        self.assertEqual(r.data[0]["public_reference"], self.old.public_reference)


class HomeTests(ESOKONITestCase):
    def test_homepage_sections(self):
        cat = make_category("Phones")
        seller = make_user()
        make_listing(seller, cat, status="published", is_featured=True)
        make_listing(seller, cat, status="draft")
        r = self.client.get(f"{API}/marketplace/home/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["featured"]), 1)
        self.assertEqual(len(r.data["recent"]), 1)
        phones = next(c for c in r.data["categories"] if c["name"] == "Phones")
        self.assertEqual(phones["count"], 1)
        self.assertEqual(r.data["recommended"], [])

    def test_recommended_from_history(self):
        cat = make_category("Phones")
        seller = make_user()
        seen = make_listing(seller, cat, status="published", title="Samsung A14 phone")
        other = make_listing(seller, cat, status="published", title="Tecno Camon phone")
        self.login(make_user())
        self.client.get(f"{API}/listings/{seen.public_reference}/")
        r = self.client.get(f"{API}/marketplace/home/")
        self.assertEqual([x["public_reference"] for x in r.data["recommended"]], [other.public_reference])
        self.assertEqual([x["public_reference"] for x in r.data["recently_viewed"]], [seen.public_reference])

    def test_share_links(self):
        l = make_listing(make_user(), make_category(), status="published")
        r = self.client.get(f"{API}/listings/{l.public_reference}/share/")
        self.assertIn(l.public_reference, r.data["url"])
        self.assertTrue(r.data["whatsapp"].startswith("https://wa.me/?text="))


class SavedAdvertAlertTests(ESOKONITestCase):
    def test_savers_told_about_price_change_and_sale(self):
        from apps.notifications.models import Notification
        seller = make_user()
        listing = make_listing(seller, make_category(), status="published", price=1000000)
        fan = self.login(make_user())
        self.client.post(f"{API}/listings/{listing.public_reference}/favourite/")
        self.login(seller)
        self.client.patch(f"{API}/my/listings/{listing.public_reference}/", {"price": "900000"}, format="json")
        self.assertTrue(Notification.objects.filter(user=fan, title__startswith="Price change").exists())
        self.client.post(f"{API}/my/listings/{listing.public_reference}/mark-sold/")
        self.assertTrue(Notification.objects.filter(user=fan, title__contains="sold").exists())

    def test_muted_kind_not_delivered(self):
        from apps.notifications.models import Notification, NotificationPreference
        from apps.notifications.services import notify
        user = make_user()
        NotificationPreference.objects.create(user=user, saved_ads=False)
        self.assertIsNone(notify(user, "saved_ad_update", "x"))
        self.assertIsNotNone(notify(user, "listing_approved", "always sent"))
        self.assertEqual(Notification.objects.filter(user=user).count(), 1)
