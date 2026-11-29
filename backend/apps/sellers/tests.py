from apps.sellers.models import public_id_for
from apps.core.factories import ESOKONITestCase, image_file, make_category, make_listing, make_places, make_user
from apps.accounts.models import UserProfile

API = "/api/v1"


class SellerProfileTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login(make_user(account_type="agent"))

    def test_get_creates_profile_if_missing(self):
        r = self.client.get(f"{API}/sellers/me/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["account_type"], "agent")
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

    def test_update_profile_and_location(self):
        d, t, loc = make_places()
        r = self.client.patch(f"{API}/sellers/me/", {
            "first_name": "Okello", "bio": "Land agent in Soroti", "whatsapp_number": "0701234567",
            "preferred_contact": "whatsapp", "location_locality": loc.id, "areas_of_operation": "Soroti, Serere"},
            format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["first_name"], "Okello")
        self.assertEqual(r.data["location_town"], t.id)
        self.assertEqual(r.data["location_district"], d.id)
        self.assertIn(loc.name, r.data["location"])

    def test_town_must_match_district(self):
        d1, _, _ = make_places()
        _, t2, _ = make_places()
        r = self.client.patch(f"{API}/sellers/me/", {"location_district": d1.id, "location_town": t2.id}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_changing_phone_clears_verification(self):
        self.user.phone_verified = True
        self.user.save()
        self.client.patch(f"{API}/sellers/me/", {"phone_number": "0788000111"}, format="json")
        self.user.refresh_from_db()
        self.assertFalse(self.user.phone_verified)

    def test_email_cannot_be_changed_here(self):
        self.client.patch(f"{API}/sellers/me/", {"email": "new@example.com"}, format="json")
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.email, "new@example.com")

    def test_avatar_upload_and_remove(self):
        r = self.client.post(f"{API}/sellers/me/avatar/", {"avatar": image_file(size=(2000, 2000))}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["avatar"])
        self.assertEqual(self.client.delete(f"{API}/sellers/me/avatar/").status_code, 204)
        self.assertFalse(UserProfile.objects.get(user=self.user).avatar)

    def test_dashboard(self):
        cat = make_category()
        make_listing(self.user, cat, status="published")
        make_listing(self.user, cat, status="draft")
        r = self.client.get(f"{API}/sellers/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["my_listings"]["published"], 1)
        self.assertEqual(r.data["my_listings"]["draft"], 1)
        self.assertEqual(r.data["live_listings"], 1)
        self.assertIn("profile photo", r.data["account"]["profile_missing"])

    def test_public_profile_hides_contacts(self):
        self.client.patch(f"{API}/sellers/me/", {"whatsapp_number": "0701234567", "bio": "Hello"}, format="json")
        make_listing(self.user, make_category(), status="published")
        self.logout()
        r = self.client.get(f"{API}/sellers/{public_id_for(self.user)}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["live_listings"], 1)
        text = str(r.data)
        self.assertNotIn("0701234567", text)
        self.assertNotIn(self.user.email, text)
        r = self.client.get(f"{API}/sellers/{public_id_for(self.user)}/listings/")
        self.assertEqual(len(r.data), 1)


class ContactPreferenceTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user(phone_number="0772111222")
        self.profile = UserProfile.objects.create(user=self.seller, whatsapp_number="0701999888")
        self.listing = make_listing(self.seller, make_category(), status="published")
        self.url = f"{API}/listings/{self.listing.public_reference}/contact/"
        self.login(make_user())

    def test_separate_whatsapp_number_used(self):
        r = self.client.get(self.url)
        self.assertEqual(r.data["phone"], "0772111222")
        self.assertEqual(r.data["whatsapp"], "256701999888")

    def test_in_app_only_hides_numbers(self):
        self.profile.preferred_contact = "in_app"
        self.profile.save()
        r = self.client.get(self.url)
        self.assertTrue(r.data["in_app_only"])
        self.assertIsNone(r.data["phone"])
        self.assertIsNone(r.data["whatsapp"])

    def test_whatsapp_only(self):
        self.profile.preferred_contact = "whatsapp"
        self.profile.save()
        r = self.client.get(self.url)
        self.assertIsNone(r.data["phone"])
        self.assertEqual(r.data["whatsapp"], "256701999888")


class AdvertiserRoleTests(ESOKONITestCase):
    def test_agent_listing_defaults_and_disclaimer(self):
        agent = self.login(make_user(account_type="agent"))
        cat = make_category()
        r = self.client.post(f"{API}/my/listings/", {
            "category": cat.id, "listing_type": "sale", "title": "Plot in Soroti city",
            "description": "Half acre plot near the main road, titled.", "price": "50000000",
            "authorisation_note": "Mandate letter from owner dated 1 Nov"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["advertiser_role"], "agent")
        self.assertEqual(r.data["authorisation_note"], "Mandate letter from owner dated 1 Nov")
        from apps.listings.models import Listing
        Listing.objects.filter(public_reference=r.data["public_reference"]).update(status="published")
        l = Listing.objects.get(public_reference=r.data["public_reference"]); l.save()
        self.logout()
        r = self.client.get(f"{API}/listings/{l.public_reference}/")
        self.assertEqual(r.data["advertiser_role"], "agent")
        self.assertIn("agent", r.data["disclaimer"])
        self.assertNotIn("authorisation_note", r.data)  # private

    def test_owner_default_for_individual(self):
        self.login(make_user())
        cat = make_category()
        r = self.client.post(f"{API}/my/listings/", {
            "category": cat.id, "listing_type": "sale", "title": "Samsung A14 phone",
            "description": "Clean phone with charger and box, 64GB."}, format="json")
        self.assertEqual(r.data["advertiser_role"], "owner")
