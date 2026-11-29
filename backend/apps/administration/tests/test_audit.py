from django.core.exceptions import PermissionDenied

from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_staff, make_user

from ..models import AdminActionLog

API = "/api/v1"


class AuditTests(ESOKONITestCase):
    def test_actions_recorded_with_before_after_ip_and_reason(self):
        listing = make_listing(make_user(), make_category(), status="pending", with_photo=True)
        mod = self.login(make_admin("listing_moderator"))
        r = self.client.post(f"{API}/admin/listings/{listing.public_reference}/reject/",
                             {"reason_code": "photos", "note": "Too dark"}, REMOTE_ADDR="10.1.2.3")
        self.assertEqual(r.status_code, 200, r.data)
        log = AdminActionLog.objects.get(action="listing.reject")
        self.assertEqual(log.actor, mod)
        self.assertEqual(log.before["status"], "pending")
        self.assertEqual(log.after["status"], "rejected")
        self.assertEqual(log.ip_address, "10.1.2.3")
        self.assertIn("Too dark", log.reason)

    def test_audit_rows_cannot_be_changed_or_deleted(self):
        log = AdminActionLog.objects.create(action="test")
        log.reason = "changed"
        with self.assertRaises(PermissionDenied):
            log.save()
        with self.assertRaises(PermissionDenied):
            log.delete()

    def test_audit_log_api_needs_permission(self):
        AdminActionLog.objects.create(action="user.suspended", target_type="user", target_id="5")
        self.login(make_admin("listing_moderator"))
        self.assertEqual(self.client.get(f"{API}/admin/audit-logs/").status_code, 403)
        self.login(make_admin("compliance_officer"))
        r = self.client.get(f"{API}/admin/audit-logs/", {"action": "user."})
        self.assertEqual(r.data["count"], 1)

    def test_old_staff_endpoints_also_audited(self):
        listing = make_listing(make_user(), make_category(), status="pending", with_photo=True)
        self.login(make_staff())
        self.client.post(f"{API}/moderation/listings/{listing.public_reference}/approve/")
        self.assertTrue(AdminActionLog.objects.filter(action="listing.approve").exists())
