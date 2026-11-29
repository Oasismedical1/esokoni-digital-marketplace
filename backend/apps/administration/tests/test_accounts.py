from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_staff, make_user
from apps.listings.models import Listing

from ..models import AccountRestriction, ComplaintCase

API = "/api/v1"


class AccountTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.ops = make_admin("operations_admin")
        self.user = make_user(phone_number="0772999000")

    def test_search_and_detail(self):
        self.login(self.ops)
        r = self.client.get(f"{API}/admin/users/", {"q": "0772999000"})
        self.assertEqual([u["id"] for u in r.data["results"]], [self.user.id])
        r = self.client.get(f"{API}/admin/users/{self.user.id}/")
        self.assertEqual(r.data["status"], "active")

    def test_suspend_for_days_then_auto_lift(self):
        listing = make_listing(self.user, make_category(), status="published")
        self.login(self.ops)
        self.assertEqual(self.client.post(f"{API}/admin/users/{self.user.id}/suspend/", {}).status_code, 400)
        r = self.client.post(f"{API}/admin/users/{self.user.id}/suspend/", {"reason": "Scam reports", "days": "7"})
        self.assertEqual(r.status_code, 200, r.data)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())  # nothing deleted
        self.assertFalse(Listing.objects.live().filter(pk=listing.pk).exists())  # but hidden
        AccountRestriction.objects.update(ends_at=timezone.now() - timedelta(minutes=1))
        call_command("admin_daily", verbosity=0)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_restricted_user_cannot_post_or_message(self):
        self.login(self.ops)
        self.client.post(f"{API}/admin/users/{self.user.id}/restrict/", {"reason": "Spamming buyers"})
        draft = make_listing(self.user, make_category(), with_photo=True)
        seller_ad = make_listing(make_user(), make_category(), status="published")
        self.login(self.user)
        r = self.client.post(f"{API}/my/listings/{draft.public_reference}/submit/")
        self.assertEqual(r.data["code"], "restricted")
        r = self.client.post(f"{API}/listings/{seller_ad.public_reference}/inquire/", {"message": "Hello there"})
        self.assertEqual(r.status_code, 400)
        self.login(self.ops)
        self.client.post(f"{API}/admin/users/{self.user.id}/activate/", {"reason": "Warned"})
        self.login(self.user)
        self.assertEqual(self.client.post(f"{API}/my/listings/{draft.public_reference}/submit/").status_code, 200)

    def test_cannot_act_on_self(self):
        self.login(self.ops)
        r = self.client.post(f"{API}/admin/users/{self.ops.id}/suspend/", {"reason": "x"})
        self.assertEqual(r.status_code, 400)

    def test_public_account_appeal_does_not_reveal_accounts(self):
        r1 = self.client.post(f"{API}/support/account-appeal/", {"email": self.user.email,
                                                                  "message": "My account was suspended by mistake, please check."})
        r2 = self.client.post(f"{API}/support/account-appeal/", {"email": "nobody@example.com",
                                                                  "message": "My account was suspended by mistake, please check."})
        self.assertEqual(r1.data, r2.data)
        self.assertEqual(ComplaintCase.objects.filter(case_type="appeal").count(), 1)
