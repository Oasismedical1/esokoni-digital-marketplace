from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, image_file, make_admin, make_category, make_listing, make_user

from ..models import Banner

API = "/api/v1"


class ContentTests(ESOKONITestCase):
    def test_pages_seed_and_edit(self):
        call_command("seed_pages", verbosity=0)
        r = self.client.get(f"{API}/pages/")
        self.assertIn("safety-tips", [p["slug"] for p in r.data])
        r = self.client.get(f"{API}/pages/safety-tips/")
        self.assertIn("See the item before you pay", r.data["body"])
        self.assertEqual(r.data["meta"]["canonical"].rsplit("/", 1)[-1], "safety-tips")
        self.login(make_admin("listing_moderator"))
        self.assertEqual(self.client.get(f"{API}/admin/content/pages/").status_code, 403)
        self.login(make_admin("operations_admin"))
        pk = next(p["id"] for p in self.client.get(f"{API}/admin/content/pages/").data if p["slug"] == "contact")
        self.client.patch(f"{API}/admin/content/pages/{pk}/", {"is_published": False}, format="json")
        self.logout()
        self.assertEqual(self.client.get(f"{API}/pages/contact/").status_code, 404)

    def test_banners_rules_schedule_and_homepage(self):
        self.login(make_admin("operations_admin"))
        r = self.client.post(f"{API}/admin/content/banners/", {"title": "Big sale", "placement": "home_hero"})
        self.assertEqual(r.status_code, 400)  # needs a picture
        r = self.client.post(f"{API}/admin/content/banners/", {"title": "Hero", "placement": "home_hero",
                                                               "image": image_file(), "link": "/categories/land"},
                             format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post(f"{API}/admin/content/banners/", {"title": "We are upgrading on Sunday",
                                                               "placement": "site_notice"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.client.post(f"{API}/admin/content/banners/", {
            "title": "x", "placement": "site_notice", "link": "javascript:alert(1)"}).status_code, 400)
        Banner.objects.create(title="Old", placement="home_hero", image="x.jpg", ends_at=timezone.now() - timedelta(days=1))
        self.logout()
        home = self.client.get(f"{API}/marketplace/home/").data
        self.assertEqual([b["title"] for b in home["banners"]["hero"]], ["Hero"])
        self.assertEqual(home["banners"]["notice"][0]["title"], "We are upgrading on Sunday")


class SeoTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.cat = make_category("Land")
        self.listing = make_listing(make_user(), self.cat, status="published", title="Half acre in Soroti", price=30000000)

    def test_meta_for_listing_and_unknown(self):
        r = self.client.get(f"{API}/seo/meta/", {"path": f"/listings/{self.listing.public_reference}"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Half acre in Soroti", r.data["og"]["og:title"])
        self.assertEqual(r.data["json_ld"]["offers"]["priceCurrency"], "UGX")
        self.assertEqual(self.client.get(f"{API}/seo/meta/", {"path": "/listings/ESK-NOPE00"}).status_code, 404)
        self.assertEqual(self.client.get(f"{API}/seo/meta/", {"path": "/"}).data["json_ld"]["@type"], "WebSite")

    def test_sitemap_robots_and_share_page(self):
        body = self.client.get(f"{API}/seo/sitemap.xml").content.decode()
        self.assertIn(self.listing.public_reference, body)
        self.assertIn("/categories/", body)
        self.assertIn("Sitemap:", self.client.get(f"{API}/seo/robots.txt").content.decode())
        r = self.client.get(f"{API}/share/listings/{self.listing.public_reference}/")
        html = r.content.decode()
        self.assertIn('property="og:title"', html)
        self.assertIn("http-equiv=\"refresh\"", html)
        self.listing.status = "sold"
        self.listing.save()
        self.assertEqual(self.client.get(f"{API}/share/listings/{self.listing.public_reference}/").status_code, 404)
