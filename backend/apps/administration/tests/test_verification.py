from django.core.files.uploadedfile import SimpleUploadedFile

from apps.businesses.models import Business, BusinessStatus
from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_user

from ..models import SellerVerification

API = "/api/v1"
PDF = b"%PDF-1.4\n%%EOF"


class VerificationTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login(make_user())
        self.officer = make_admin("verification_officer")

    def test_person_verification_flow_and_badge(self):
        listing = make_listing(self.user, make_category(), status="published")
        self.client.post(f"{API}/verification/me/", {"kind": "agent", "notes": "Property agent in Soroti"})
        self.assertEqual(self.client.post(f"{API}/verification/me/agent/submit/").status_code, 400)  # no documents
        r = self.client.post(f"{API}/verification/me/agent/documents/",
                             {"doc_type": "national_id", "file": SimpleUploadedFile("id.pdf", PDF, "application/pdf")},
                             format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.client.post(f"{API}/verification/me/agent/submit/").data["status"], "pending")
        self.login(self.officer)
        q = self.client.get(f"{API}/admin/verifications/", {"type": "agent"}).data
        self.assertEqual(len(q), 1)
        v = SellerVerification.objects.get()
        doc_id = v.documents.get().id
        r = self.client.get(f"{API}/admin/verification-documents/{doc_id}/")
        self.assertEqual(r.status_code, 200)
        r = self.client.post(f"{API}/admin/verifications/people/{v.id}/decide/", {"action": "approve"})
        self.assertEqual(r.data["status"], "verified")
        self.logout()
        card = self.client.get(f"{API}/listings/{listing.public_reference}/").data
        self.assertTrue(card["seller_verified"])
        refs = [x["public_reference"] for x in self.client.get(f"{API}/marketplace/search/", {"verified": "true"}).data["results"]]
        self.assertEqual(refs, [listing.public_reference])

    def test_documents_private_from_other_staff(self):
        self.client.post(f"{API}/verification/me/", {"kind": "individual"})
        self.client.post(f"{API}/verification/me/individual/documents/",
                         {"file": SimpleUploadedFile("id.pdf", PDF, "application/pdf")}, format="multipart")
        doc_id = SellerVerification.objects.get().documents.get().id
        self.login(make_admin("finance_officer"))
        self.assertEqual(self.client.get(f"{API}/admin/verification-documents/{doc_id}/").status_code, 403)

    def test_business_queue_and_decisions(self):
        owner = make_user()
        biz = Business.objects.create(name="Agro Shop", owner=owner, status=BusinessStatus.PENDING)
        self.login(self.officer)
        rows = self.client.get(f"{API}/admin/verifications/", {"type": "business"}).data
        self.assertEqual(rows[0]["name"], "Agro Shop")
        url = f"{API}/admin/verifications/businesses/{biz.id}/decide/"
        self.assertEqual(self.client.post(url, {"action": "reject"}).status_code, 400)  # needs reason
        r = self.client.post(url, {"action": "request_documents", "reason": "Trading licence"})
        self.assertEqual(r.data["status"], "needs_documents")
