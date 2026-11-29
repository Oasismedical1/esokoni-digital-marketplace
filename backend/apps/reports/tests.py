from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_staff, make_user
from apps.listings.models import Listing
from apps.notifications.models import Notification

from .models import Report

API = "/api/v1"


class ReportTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.staff = make_staff()
        self.seller = make_user()
        self.buyer = make_user()
        self.listing = make_listing(self.seller, make_category(), status="published")

    def report(self, **data):
        self.login(self.buyer)
        payload = {"target_type": "listing", "target": self.listing.public_reference, "reason": "scam"}
        payload.update(data)
        return self.client.post(f"{API}/reports/", payload)

    def test_report_advert_notifies_staff_and_blocks_duplicates(self):
        r = self.report(details="Asked me to pay before viewing")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(Notification.objects.filter(user=self.staff, title__startswith="New report").exists())
        self.assertEqual(self.report().status_code, 400)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "published")  # a report alone removes nothing

    def test_guests_and_self_reports_refused(self):
        self.logout()
        r = self.client.post(f"{API}/reports/", {"target_type": "listing", "target": self.listing.public_reference, "reason": "scam"})
        self.assertEqual(r.status_code, 401)
        self.login(self.seller)
        r = self.client.post(f"{API}/reports/", {"target_type": "listing", "target": self.listing.public_reference, "reason": "scam"})
        self.assertEqual(r.status_code, 400)

    def test_other_reason_needs_details(self):
        self.assertEqual(self.report(reason="other").status_code, 400)

    def test_staff_suspends_advert_and_reporter_is_told(self):
        rid = self.report().data["id"]
        self.login(self.staff)
        self.assertEqual([x["id"] for x in self.client.get(f"{API}/moderation/reports/").data["results"]], [rid])
        r = self.client.post(f"{API}/moderation/reports/{rid}/resolve/", {"outcome": "ad_suspended", "note": "Confirmed scam"})
        self.assertEqual(r.status_code, 200, r.data)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "suspended")
        self.assertTrue(Notification.objects.filter(user=self.buyer, kind="report_update").exists())
        self.login(self.buyer)
        mine = self.client.get(f"{API}/reports/mine/").data["results"][0]
        self.assertEqual(mine["status"], "resolved")
        self.assertEqual(mine["outcome_note"], "Confirmed scam")
        self.assertNotIn("admin_notes", mine)

    def test_seller_suspension_hides_all_their_adverts(self):
        rid = self.report().data["id"]
        self.login(self.staff)
        self.client.post(f"{API}/moderation/reports/{rid}/resolve/", {"outcome": "seller_suspended"})
        self.seller.refresh_from_db()
        self.assertFalse(self.seller.is_active)
        self.assertFalse(Listing.objects.live().filter(pk=self.listing.pk).exists())

    def test_no_violation_and_non_staff_blocked(self):
        rid = self.report().data["id"]
        self.assertEqual(self.client.get(f"{API}/moderation/reports/").status_code, 403)
        self.login(self.staff)
        self.client.post(f"{API}/moderation/reports/{rid}/resolve/", {"outcome": "no_violation"})
        self.assertEqual(Report.objects.get().outcome, "no_violation")
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, "published")

    def test_report_seller_and_business(self):
        r = self.report(target_type="user", target=str(self.seller.id), reason="harassment")
        self.assertEqual(r.status_code, 201, r.data)
        from apps.businesses.models import Business, BusinessStatus
        b = Business.objects.create(name="Fake Motors", owner=self.seller, status=BusinessStatus.VERIFIED)
        r = self.report(target_type="business", target=b.slug, reason="fake")
        self.assertEqual(r.status_code, 201, r.data)
        self.login(self.staff)
        r = self.client.post(f"{API}/moderation/reports/{r.data['id']}/resolve/", {"outcome": "seller_suspended"})
        b.refresh_from_db()
        self.assertEqual(b.status, "suspended")
