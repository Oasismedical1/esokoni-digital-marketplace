from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_user
from apps.notifications.models import Notification

from ..models import ComplaintCase

API = "/api/v1"


class CaseTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.buyer = self.login(make_user())
        self.listing = make_listing(make_user(), make_category(), status="published")
        self.support = make_admin("support_officer")

    def open(self, **extra):
        data = {"case_type": "complaint", "category": "fraud", "subject": "Seller asked for money first",
                "description": "He asked me to send a deposit before viewing the car.", "listing": self.listing.public_reference}
        data.update(extra)
        return self.client.post(f"{API}/support/cases/", data)

    def test_full_case_lifecycle(self):
        r = self.open()
        self.assertEqual(r.status_code, 201, r.data)
        number = r.data["number"]
        self.assertTrue(number.startswith("CASE-"))
        case = ComplaintCase.objects.get()
        self.assertEqual(case.priority, "high")  # fraud
        self.assertEqual(case.against_user, self.listing.seller)
        r = self.client.post(f"{API}/support/cases/{number}/evidence/",
                             {"file": SimpleUploadedFile("chat.png", b"\x89PNG\r\n\x1a\n" + b"0" * 50, "image/png")},
                             format="multipart")
        self.assertEqual(r.status_code, 201, r.data)

        self.login(self.support)
        r = self.client.post(f"{API}/admin/cases/{number}/assign/", {"user_id": self.support.id})
        self.assertEqual(r.data["status"], "assigned")
        self.client.post(f"{API}/admin/cases/{number}/message/", {"body": "Seller has 3 other reports", "internal": "true"})
        self.client.post(f"{API}/admin/cases/{number}/message/", {"body": "Thank you, we are investigating.", "awaiting_user": "false"})
        r = self.client.post(f"{API}/admin/cases/{number}/resolve/", {"resolution": "The seller's account was suspended."})
        self.assertEqual(r.data["status"], "resolved")
        self.assertIsNotNone(r.data["hours_to_resolve"])

        self.login(self.buyer)
        r = self.client.get(f"{API}/support/cases/{number}/")
        bodies = [m["body"] for m in r.data["messages"]]
        self.assertIn("Thank you, we are investigating.", bodies)
        self.assertNotIn("Seller has 3 other reports", bodies)  # internal note hidden
        self.assertTrue(Notification.objects.filter(user=self.buyer, title__contains="resolved").exists())

    def test_dispute_carries_no_guarantee_note(self):
        r = self.open(case_type="dispute", category="other")
        self.assertIn("cannot guarantee", r.data["note"])

    def test_cannot_assign_to_someone_without_complaint_rights(self):
        number = self.open().data["number"]
        self.login(self.support)
        r = self.client.post(f"{API}/admin/cases/{number}/assign/", {"user_id": make_admin("finance_officer").id})
        self.assertEqual(r.status_code, 400)

    def test_users_see_only_their_cases(self):
        number = self.open().data["number"]
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/support/cases/{number}/").status_code, 404)
