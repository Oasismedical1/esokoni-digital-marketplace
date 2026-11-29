from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.businesses.models import Business, BusinessMembership, BusinessStatus, MembershipRole

API = "/api/v1"


class BusinessFixTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.biz = Business.objects.create(name="Soroti Motors", owner=self.owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)

    def test_business_listings_endpoint_shows_live_ads(self):
        live = make_listing(self.owner, make_category(), status="published", business=self.biz)
        make_listing(self.owner, make_category(), status="draft", business=self.biz)
        r = self.client.get(f"{API}/businesses/{self.biz.id}/listings/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["public_reference"] for x in r.data], [live.public_reference])
        r = self.client.get(f"{API}/businesses/{self.biz.id}/")
        self.assertEqual(r.data["listings_count"], 1)

    def test_stranger_cannot_delete_business(self):
        self.login(make_user())
        self.assertEqual(self.client.delete(f"{API}/businesses/{self.biz.id}/").status_code, 403)
        self.assertTrue(Business.objects.filter(pk=self.biz.pk).exists())

    def test_admin_member_cannot_change_owner_or_verification(self):
        other = make_user()
        self.login(self.owner)
        r = self.client.patch(f"{API}/businesses/{self.biz.id}/", {"owner": other.id, "verified_at": "2020-01-01T00:00:00Z",
                                                                  "description": "Cars and spares"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.biz.refresh_from_db()
        self.assertEqual(self.biz.owner, self.owner)
        self.assertIsNone(self.biz.verified_at)
        self.assertEqual(self.biz.description, "Cars and spares")

    def test_stranger_cannot_edit(self):
        self.login(make_user())
        r = self.client.patch(f"{API}/businesses/{self.biz.id}/", {"description": "hacked"}, format="json")
        self.assertEqual(r.status_code, 403)


# ---------------- Stage 5b security ----------------
import os
from datetime import timedelta

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.businesses.models import BusinessDocument
from apps.core.factories import make_staff
from apps.listings import services as listing_services
from apps.listings.models import Listing

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def pdf_file(name="licence.pdf", content=PDF):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


class DocumentSecurityTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.biz = Business.objects.create(name="Teso Electronics", owner=self.owner, status=BusinessStatus.DRAFT)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)
        self.url = f"{API}/businesses/{self.biz.id}/documents/"

    def upload(self, f=None, doc_type="licence"):
        return self.client.post(self.url, {"doc_type": doc_type, "file": f or pdf_file()}, format="multipart")

    def test_upload_goes_to_private_folder_and_hides_path(self):
        self.login(self.owner)
        r = self.upload()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn("file", r.data)
        self.assertTrue(r.data["download_url"].endswith(f"/documents/{r.data['id']}/download/"))
        self.assertEqual(r.data["original_name"], "licence.pdf")
        doc = BusinessDocument.objects.get()
        self.assertTrue(os.path.exists(os.path.join(settings.PRIVATE_MEDIA_ROOT, doc.file.name)))
        self.assertFalse(os.path.exists(os.path.join(settings.MEDIA_ROOT, doc.file.name)))
        self.assertNotIn("licence", doc.file.name)  # stored under a random name
        with self.assertRaises(ValueError):
            doc.file.url

    def test_owner_can_download(self):
        self.login(self.owner)
        doc_id = self.upload().data["id"]
        r = self.client.get(f"{self.url}{doc_id}/download/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), PDF)
        self.assertIn("no-store", r["Cache-Control"])

    def test_strangers_viewers_and_guests_cannot_see_documents(self):
        self.login(self.owner)
        doc_id = self.upload().data["id"]
        viewer = make_user()
        BusinessMembership.objects.create(business=self.biz, user=viewer, role=MembershipRole.VIEWER)
        for who in (make_user(), viewer):
            self.login(who)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.get(f"{self.url}{doc_id}/download/").status_code, 403)
        self.logout()
        self.assertEqual(self.client.get(f"{self.url}{doc_id}/download/").status_code, 401)

    def test_staff_can_download(self):
        self.login(self.owner)
        doc_id = self.upload().data["id"]
        self.login(make_staff())
        self.assertEqual(self.client.get(f"{self.url}{doc_id}/download/").status_code, 200)

    def test_fake_or_wrong_files_rejected(self):
        self.login(self.owner)
        r = self.upload(pdf_file("virus.exe", b"MZ\x90\x00"))
        self.assertEqual(r.status_code, 400)
        r = self.upload(pdf_file("fake.pdf", b"this is not a pdf at all"))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(BusinessDocument.objects.count(), 0)

    def test_document_list_never_contains_file_address(self):
        self.login(self.owner)
        self.upload()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("/media/", str(r.data))


class SuspensionTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.staff = make_staff()
        self.biz = Business.objects.create(name="Soroti Motors", owner=self.owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)
        self.cat = make_category()
        self.live = make_listing(self.owner, self.cat, status="published", business=self.biz)
        self.pending = make_listing(self.owner, self.cat, status="pending", business=self.biz)
        self.own_suspended = make_listing(self.owner, self.cat, status="suspended", business=self.biz,
                                          review_notes="Fake photos")
        self.personal = make_listing(self.owner, self.cat, status="published")  # not a business ad

    def verify(self, action, reason=""):
        self.login(self.staff)
        return self.client.post(f"{API}/businesses/{self.biz.id}/verify/", {"action": action, "reason": reason})

    def test_suspend_needs_reason(self):
        self.assertEqual(self.verify("suspend").status_code, 400)

    def test_suspending_business_takes_its_ads_down(self):
        r = self.verify("suspend", "Fraud reports")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["ads_taken_down"], 2)
        self.live.refresh_from_db(); self.pending.refresh_from_db(); self.personal.refresh_from_db()
        self.assertEqual(self.live.status, "suspended")
        self.assertEqual(self.pending.status, "suspended")
        self.assertEqual(self.personal.status, "published")  # owner's personal ad untouched
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/{self.live.public_reference}/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}/listings/{self.personal.public_reference}/").status_code, 200)

    def test_reinstating_restores_only_ads_taken_down_by_suspension(self):
        self.verify("suspend", "Checking documents")
        r = self.verify("approve")
        self.assertEqual(r.data["ads_restored"], 2)
        self.live.refresh_from_db(); self.own_suspended.refresh_from_db()
        self.pending.refresh_from_db()
        self.assertEqual(self.live.status, "published")
        self.assertEqual(self.pending.status, "pending")  # never approved, so back to review
        self.assertEqual(self.own_suspended.status, "suspended")  # was suspended for its own reason

    def test_restored_ad_past_expiry_becomes_expired(self):
        self.verify("suspend", "Checking")
        Listing.objects.filter(pk=self.live.pk).update(expires_at=timezone.now() - timedelta(days=1))
        self.verify("approve")
        self.live.refresh_from_db()
        self.assertEqual(self.live.status, "expired")

    def test_suspended_business_cannot_submit_or_get_approved(self):
        draft = make_listing(self.owner, self.cat, status="draft", business=self.biz, with_photo=True)
        self.verify("suspend", "Fraud")
        with self.assertRaises(listing_services.ListingActionError):
            listing_services.submit(draft, self.owner)
        self.pending.refresh_from_db()
        with self.assertRaises(listing_services.ListingActionError):
            listing_services.approve(self.pending, self.staff)

    def test_live_queryset_hides_ads_of_inactive_or_suspended_business(self):
        Business.objects.filter(pk=self.biz.pk).update(is_active=False)
        self.assertFalse(Listing.objects.live().filter(pk=self.live.pk).exists())
        self.assertTrue(Listing.objects.live().filter(pk=self.personal.pk).exists())
        Business.objects.filter(pk=self.biz.pk).update(is_active=True, status=BusinessStatus.SUSPENDED)
        self.assertFalse(Listing.objects.live().filter(pk=self.live.pk).exists())


class VisibilityTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.verified = Business.objects.create(name="Verified Shop", owner=self.owner, status=BusinessStatus.VERIFIED)
        self.pending = Business.objects.create(name="Pending Shop", owner=self.owner, status=BusinessStatus.PENDING)
        self.draft = Business.objects.create(name="Draft Shop", owner=self.owner, status=BusinessStatus.DRAFT)
        self.rejected = Business.objects.create(name="Rejected Shop", owner=self.owner, status=BusinessStatus.REJECTED)
        self.suspended = Business.objects.create(name="Suspended Shop", owner=self.owner, status=BusinessStatus.SUSPENDED)

    def test_directory_shows_only_verified(self):
        r = self.client.get(f"{API}/businesses/")
        names = [b["name"] for b in r.data["results"]] if isinstance(r.data, dict) else [b["name"] for b in r.data]
        self.assertEqual(names, ["Verified Shop"])

    def test_public_can_open_verified_and_pending_only(self):
        for b, code in [(self.verified, 200), (self.pending, 200), (self.draft, 404),
                        (self.rejected, 404), (self.suspended, 404)]:
            self.assertEqual(self.client.get(f"{API}/businesses/{b.id}/").status_code, code, b.name)
            self.assertEqual(self.client.get(f"{API}/businesses/{b.id}/listings/").status_code, code, b.name)

    def test_owner_and_staff_can_still_open_hidden_businesses(self):
        self.login(self.owner)
        r = self.client.get(f"{API}/businesses/{self.rejected.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("rejection_reason", r.data)  # owner sees the full record
        self.login(make_staff())
        self.assertEqual(self.client.get(f"{API}/businesses/{self.suspended.id}/").status_code, 200)

    def test_inactive_business_hidden(self):
        Business.objects.filter(pk=self.verified.pk).update(is_active=False)
        self.assertEqual(self.client.get(f"{API}/businesses/{self.verified.id}/").status_code, 404)


# ---------------- Stage 4 completion ----------------
from apps.businesses.models import BusinessActivity, MembershipStatus
from apps.notifications.models import Notification


class StaffRulesTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.biz = Business.objects.create(name="Teso Electronics", owner=self.owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)
        self.admin = make_user()
        self.admin_m = BusinessMembership.objects.create(business=self.biz, user=self.admin, role=MembershipRole.ADMIN)
        self.clerk = make_user()
        self.clerk_m = BusinessMembership.objects.create(business=self.biz, user=self.clerk, role=MembershipRole.LISTING_MANAGER)
        self.members = f"{API}/businesses/{self.biz.id}/members/"

    def test_invalid_role_or_status_rejected(self):
        self.login(self.owner)
        r = self.client.post(self.members, {"email": make_user().email, "role": "boss"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.patch(f"{self.members}{self.clerk_m.id}/", {"status": "whatever"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.patch(f"{self.members}{self.clerk_m.id}/", {"role": "owner"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_cannot_change_own_membership(self):
        self.login(self.admin)
        r = self.client.patch(f"{self.members}{self.admin_m.id}/", {"role": "viewer"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_admin_cannot_manage_other_admins_or_create_admins(self):
        other_admin = make_user()
        m = BusinessMembership.objects.create(business=self.biz, user=other_admin, role=MembershipRole.ADMIN)
        self.login(self.admin)
        self.assertEqual(self.client.delete(f"{self.members}{m.id}/").status_code, 403)
        r = self.client.post(self.members, {"email": make_user().email, "role": "admin"}, format="json")
        self.assertEqual(r.status_code, 403)
        # but an admin can manage ordinary staff
        r = self.client.patch(f"{self.members}{self.clerk_m.id}/", {"status": "suspended"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_added_staff_gets_notified_and_activity_logged(self):
        self.login(self.owner)
        newbie = make_user()
        r = self.client.post(self.members, {"email": newbie.email, "role": "viewer"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Notification.objects.filter(user=newbie).exists())
        self.assertTrue(BusinessActivity.objects.filter(business=self.biz, action="staff_added").exists())

    def test_manager_limited_edit(self):
        manager = make_user()
        BusinessMembership.objects.create(business=self.biz, user=manager, role=MembershipRole.MANAGER)
        self.login(manager)
        url = f"{API}/businesses/{self.biz.id}/"
        self.assertEqual(self.client.patch(url, {"description": "Phones and TVs"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"name": "Renamed"}, format="json").status_code, 403)
        self.login(self.clerk)
        self.assertEqual(self.client.patch(url, {"description": "x"}, format="json").status_code, 403)

    def test_activity_visible_to_managers_not_listing_managers(self):
        self.login(self.clerk)
        cat = make_category()
        r = self.client.post(f"{API}/my/listings/", {"category": cat.id, "listing_type": "sale", "title": "LG Smart TV 43 inch",
                                                     "description": "Brand new TV with one year warranty.",
                                                     "business": self.biz.id}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["advertiser_role"], "business")
        self.assertEqual(self.client.get(f"{API}/businesses/{self.biz.id}/activity/").status_code, 403)
        self.login(self.owner)
        r = self.client.get(f"{API}/businesses/{self.biz.id}/activity/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("listing_created", [a["action"] for a in r.data["results"]])

    def test_business_dashboard_for_members_only(self):
        make_listing(self.owner, make_category(), status="published", business=self.biz)
        self.login(self.clerk)
        r = self.client.get(f"{API}/businesses/{self.biz.id}/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["live_listings"], 1)
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/businesses/{self.biz.id}/dashboard/").status_code, 403)


class OwnershipTransferTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user(password="Owner-Pass!1")
        self.biz = Business.objects.create(name="Soroti Motors", owner=self.owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)
        self.heir = make_user()
        BusinessMembership.objects.create(business=self.biz, user=self.heir, role=MembershipRole.MANAGER)
        self.url = f"{API}/businesses/{self.biz.id}/transfer-ownership/"

    def test_needs_password_and_existing_member(self):
        self.login(self.owner)
        r = self.client.post(self.url, {"email": self.heir.email, "password": "wrong"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(self.url, {"email": make_user().email, "password": "Owner-Pass!1"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_transfer(self):
        self.login(self.owner)
        r = self.client.post(self.url, {"email": self.heir.email, "password": "Owner-Pass!1"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.biz.refresh_from_db()
        self.assertEqual(self.biz.owner, self.heir)
        roles = dict(self.biz.memberships.values_list("user_id", "role"))
        self.assertEqual(roles[self.heir.id], MembershipRole.OWNER)
        self.assertEqual(roles[self.owner.id], MembershipRole.ADMIN)
        # old owner can no longer transfer
        r = self.client.post(self.url, {"email": self.heir.email, "password": "Owner-Pass!1"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_only_owner(self):
        self.login(self.heir)
        r = self.client.post(self.url, {"email": self.heir.email, "password": "x"}, format="json")
        self.assertEqual(r.status_code, 403)


class VerificationFlowTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user()
        self.staff = make_staff()
        self.biz = Business.objects.create(name="Agro Dealers Soroti", owner=self.owner, status=BusinessStatus.DRAFT)
        BusinessMembership.objects.create(business=self.biz, user=self.owner, role=MembershipRole.OWNER)

    def submit(self):
        self.login(self.owner)
        return self.client.post(f"{API}/businesses/{self.biz.id}/submit-verification/")

    def decide(self, action, reason=""):
        self.login(self.staff)
        return self.client.post(f"{API}/businesses/{self.biz.id}/verify/", {"action": action, "reason": reason}, format="json")

    def test_cannot_approve_a_draft(self):
        r = self.decide("approve")
        self.assertEqual(r.status_code, 400)

    def test_request_documents_then_resubmit_and_approve(self):
        self.assertEqual(self.submit().status_code, 200)
        self.assertEqual(self.decide("under_review").status_code, 200)
        self.assertEqual(self.decide("request_documents").status_code, 400)  # reason needed
        r = self.decide("request_documents", "Trading licence")
        self.assertEqual(r.data["status"], "needs_documents")
        self.assertTrue(Notification.objects.filter(user=self.owner, title__icontains="More documents").exists())
        # still publicly visible while documents are being added
        self.logout()
        self.assertEqual(self.client.get(f"{API}/businesses/{self.biz.id}/").status_code, 200)
        self.assertEqual(self.submit().data["status"], "pending")
        r = self.decide("approve")
        self.assertEqual(r.data["status"], "verified")
        self.login(self.owner)
        hist = self.client.get(f"{API}/businesses/{self.biz.id}/verification-history/").data
        self.assertEqual(hist[0]["to_status"], "verified")

    def test_old_submit_address_still_works(self):
        self.login(self.owner)
        r = self.client.post(f"{API}/businesses/{self.biz.id}/submit_verification/")
        self.assertEqual(r.status_code, 200)


class StorefrontTests(ESOKONITestCase):
    def test_open_by_slug_with_storefront_details(self):
        owner = make_user()
        biz = Business.objects.create(name="Teso Electronics", owner=owner, status=BusinessStatus.VERIFIED,
                                      whatsapp="0772555666")
        cat = make_category("Phones")
        make_listing(owner, cat, status="published", business=biz)
        r = self.client.get(f"{API}/businesses/{biz.slug}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["slug"], "teso-electronics")
        self.assertTrue(r.data["verified"])
        self.assertEqual(r.data["whatsapp_url"], "https://wa.me/256772555666")
        self.assertEqual([c["name"] for c in r.data["active_categories"]], ["Phones"])
        self.assertIn("not a guarantee", r.data["verification_note"])
        r = self.client.get(f"{API}/businesses/{biz.slug}/listings/")
        self.assertEqual(len(r.data), 1)

    def test_directory_search(self):
        owner = make_user()
        Business.objects.create(name="Teso Electronics", owner=owner, status=BusinessStatus.VERIFIED, business_type="retail")
        Business.objects.create(name="Soroti Motors", owner=owner, status=BusinessStatus.VERIFIED, business_type="dealer")
        r = self.client.get(f"{API}/businesses/", {"type": "dealer"})
        self.assertEqual([b["name"] for b in r.data["results"]], ["Soroti Motors"])
        r = self.client.get(f"{API}/businesses/", {"q": "teso"})
        self.assertEqual([b["name"] for b in r.data["results"]], ["Teso Electronics"])
