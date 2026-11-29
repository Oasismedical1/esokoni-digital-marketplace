from django.core.management import call_command

from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_staff, make_user

API = "/api/v1"


class RolePermissionTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.listing = make_listing(make_user(), make_category(), status="pending", with_photo=True)

    def test_ordinary_users_and_plain_staff_locked_out(self):
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 403)
        plain_staff = make_user(is_staff=True)  # is_staff alone is not enough
        self.login(plain_staff)
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 403)
        self.logout()
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 401)

    def test_moderator_can_moderate_but_not_touch_money(self):
        self.login(make_admin("listing_moderator"))
        self.assertEqual(self.client.post(f"{API}/admin/listings/{self.listing.public_reference}/approve/").status_code, 200)
        self.assertEqual(self.client.get(f"{API}/billing/admin/summary/").status_code, 403)
        self.assertEqual(self.client.post(f"{API}/admin/users/1/suspend/", {"reason": "x"}).status_code, 403)

    def test_finance_officer_cannot_verify_or_moderate(self):
        self.login(make_admin("finance_officer"))
        self.assertEqual(self.client.get(f"{API}/billing/admin/summary/").status_code, 200)
        self.assertEqual(self.client.post(f"{API}/admin/listings/{self.listing.public_reference}/approve/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}/admin/verifications/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}/moderation/listings/").status_code, 403)

    def test_analytics_officer_is_read_only(self):
        self.login(make_admin("analytics_officer"))
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 200)
        self.assertEqual(self.client.get(f"{API}/admin/users/").status_code, 403)
        self.assertEqual(self.client.post(f"{API}/admin/listings/{self.listing.public_reference}/approve/").status_code, 403)

    def test_support_officer_cannot_suspend_admins(self):
        target_admin = make_admin("listing_moderator")
        self.login(make_admin("operations_admin"))
        r = self.client.post(f"{API}/admin/users/{target_admin.id}/suspend/", {"reason": "test"})
        self.assertEqual(r.status_code, 400)
        target_admin.refresh_from_db()
        self.assertTrue(target_admin.is_active)

    def test_dashboard_shows_only_permitted_sections(self):
        self.login(make_admin("finance_officer"))
        a = self.client.get(f"{API}/admin/dashboard/").data["attention"]
        self.assertIn("payments_to_confirm", a)
        self.assertNotIn("adverts_pending_review", a)
        self.login(make_staff())
        a = self.client.get(f"{API}/admin/dashboard/").data["attention"]
        self.assertEqual(a["adverts_pending_review"], 1)

    def test_staff_management(self):
        call_command("admin_seed_roles", verbosity=0)
        boss = self.login(make_staff())
        user = make_user()
        r = self.client.post(f"{API}/admin/staff/", {"user_id": user.id, "roles": ["verification_officer"]}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.login(user)
        self.assertEqual(self.client.get(f"{API}/admin/verifications/").status_code, 200)
        self.login(boss)
        r = self.client.post(f"{API}/admin/staff/{r.data['id']}/deactivate/", {"reason": "Left the company"})
        self.assertEqual(r.status_code, 200)
        user.refresh_from_db()
        self.login(user)
        self.assertEqual(self.client.get(f"{API}/admin/verifications/").status_code, 403)

    def test_only_superuser_makes_super_admins(self):
        self.login(make_admin("operations_admin", "super_admin"))
        # an admin holding the super role via profile is not a Django superuser
        r = self.client.post(f"{API}/admin/staff/", {"user_id": make_user().id, "roles": ["super_admin"]}, format="json")
        self.assertEqual(r.status_code, 403)
