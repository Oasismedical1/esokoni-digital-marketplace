import json
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.categories.models import CategoryFieldValue
from apps.core.factories import (ESOKONITestCase, make_admin, make_category, make_field, make_listing, make_places,
                                 make_staff, make_user)
from apps.listings.models import Listing

from ..models import (AccountEvent, AdminActionLog, ConsentRecord, DataRequest, PolicyDocument, RiskAlert,
                      RiskAssessment, SecurityIncident)
from ..services import platform, risk

API = "/api/v1"


class RiskTests(ESOKONITestCase):
    def test_failed_logins_raise_alert_not_punishment(self):
        user = make_user(email="target@example.com")
        for _ in range(5):
            self.client.post(f"{API}/auth/login/", {"email": "target@example.com", "password": "wrong-pass"})
            cache.clear()  # keep the login throttle out of the way
        alert = RiskAlert.objects.get(kind="failed_logins", user=user)
        self.assertEqual(alert.level, "medium")
        user.refresh_from_db()
        self.assertTrue(user.is_active)  # an alert never suspends anyone
        self.assertEqual(AccountEvent.objects.filter(kind="login_failed").count(), 5)

    def test_scan_shared_phone_and_repeated_reports(self):
        for _ in range(3):
            make_user(phone_number="0700111222")
        seller = make_user()
        listing = make_listing(seller, make_category(), status="published")
        from apps.reports.models import Report
        for _ in range(3):
            Report.objects.create(reporter=make_user(), target_type="listing", listing=listing, reported_user=seller,
                                  reason="scam")
        risk.scan()
        self.assertEqual(RiskAlert.objects.filter(kind="shared_phone", user__phone_number="0700111222").count(), 3)
        high = RiskAlert.objects.get(kind="repeated_reports", user=seller)
        self.assertEqual(high.level, "high")
        self.assertEqual(RiskAssessment.objects.get(user=seller).level, "high")
        risk.scan()  # no duplicates on re-run
        self.assertEqual(RiskAlert.objects.filter(kind="repeated_reports").count(), 1)

    def test_review_needs_note_and_lowers_score(self):
        u = make_user()
        alert, _ = risk.raise_alert("shared_phone", "medium", "test", user=u)
        self.login(make_admin("operations_admin"))
        url = f"{API}/admin/risk-alerts/{alert.id}/review/"
        self.assertEqual(self.client.post(url, {"status": "closed_no_action"}).status_code, 400)
        r = self.client.post(url, {"status": "closed_no_action", "note": "Family members sharing a phone"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(RiskAssessment.objects.get(user=u).score, 0)
        self.login(make_admin("finance_officer"))
        self.assertEqual(self.client.get(f"{API}/admin/risk-alerts/").status_code, 403)


class FinanceAndAnalyticsTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        call_command("billing_seed", verbosity=0)
        from apps.billing.models import Invoice, PaymentAttempt, Receipt
        self.seller = make_user()
        d, _, _ = make_places()
        from apps.accounts.models import UserProfile
        UserProfile.objects.create(user=self.seller, location_district=d)
        inv = Invoice.objects.create(number="INV-TEST-1", user=self.seller, description="Individual", subtotal=10000,
                                     total=10000, status="paid", paid_at=timezone.now())
        a = PaymentAttempt.objects.create(invoice=inv, merchant_reference="INV-TEST-1-P1", amount=10000, status="completed",
                                          provider="pesapal", paid_amount=10000, completed_at=timezone.now(),
                                          order_tracking_id="t1")
        Receipt.objects.create(number="RCP-TEST-1", invoice=inv, attempt=a, amount=10000)
        stuck = Invoice.objects.create(number="INV-TEST-2", user=self.seller, description="x", total=5000)
        p = PaymentAttempt.objects.create(invoice=stuck, merchant_reference="INV-TEST-2-P1", amount=5000, status="pending")
        PaymentAttempt.objects.filter(pk=p.pk).update(created_at=timezone.now() - timedelta(days=2))
        self.district = d

    def test_finance_overview_and_fees(self):
        self.login(make_admin("finance_officer"))
        r = self.client.get(f"{API}/admin/finance/overview/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Decimal(r.data["revenue"]["gross"]), Decimal("10000"))
        self.assertEqual(Decimal(r.data["revenue"]["estimated_gateway_fees"]), Decimal("350"))
        self.assertEqual(r.data["revenue_by_district"][0]["district"], self.district.name)

    def test_reconciliation_flags_stuck_payment(self):
        self.login(make_admin("finance_officer"))
        r = self.client.get(f"{API}/admin/finance/reconciliation/", {"problems": "1"})
        self.assertEqual([x["reference"] for x in r.data["rows"]], ["INV-TEST-2-P1"])
        self.assertIn("over 24 hours", r.data["rows"][0]["problems"])

    def test_exports_need_permission_and_are_audited(self):
        self.login(make_admin("analytics_officer"))
        r = self.client.get(f"{API}/admin/reports/listings/", {"file": "csv"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        self.assertEqual(self.client.get(f"{API}/admin/reports/revenue/").status_code, 403)
        self.assertTrue(AdminActionLog.objects.filter(action="report.exported").exists())
        r = self.client.get(f"{API}/admin/reports/listings/", {"file": "html"})
        self.assertIn(b"Save as PDF", r.content)

    def test_analytics_hides_revenue_from_non_finance(self):
        make_listing(self.seller, make_category(), status="published", district=self.district)
        self.login(make_admin("analytics_officer"))
        r = self.client.get(f"{API}/admin/analytics/", {"group": "week"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["growth"]["active_sellers"], 1)
        self.assertNotIn("revenue", r.data["commercial"])
        self.login(make_staff())
        self.assertIn("revenue", self.client.get(f"{API}/admin/analytics/").data["commercial"])


class CatalogueGovernanceTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.ops = make_admin("operations_admin")
        self.cat = make_category("Land")

    def test_define_details_with_rules_and_new_types(self):
        self.login(self.ops)
        url = f"{API}/admin/categories/{self.cat.id}/fields/"
        self.assertEqual(self.client.post(url, {"label": "Size", "field_type": "measurement"}).status_code, 400)  # unit
        self.client.post(url, {"label": "Size", "field_type": "measurement", "unit": "acres", "min_value": "0.01"})
        self.client.post(url, {"label": "Features", "field_type": "multichoice", "choices": "Titled\nFenced\nWater"})
        self.client.post(url, {"label": "Plot district", "key": "plot_district", "field_type": "location"})
        d, _, _ = make_places()
        seller = self.login(make_user())
        base = {"category": self.cat.id, "listing_type": "sale", "title": "Half acre plot", "price": "30000000",
                "description": "Titled half acre plot near the main road."}
        r = self.client.post(f"{API}/my/listings/", dict(base, attributes={"size": "0"}), format="json")
        self.assertEqual(r.status_code, 400)  # below minimum
        r = self.client.post(f"{API}/my/listings/", dict(base, attributes={
            "size": "0.50", "features": ["fenced", "Titled"], "plot_district": d.slug}), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["attributes"], {"size": "0.5", "features": "Fenced|Titled", "plot_district": d.slug})
        Listing.objects.filter(public_reference=r.data["public_reference"]).update(status="published")
        l = Listing.objects.get(public_reference=r.data["public_reference"]); l.save()
        refs = [x["public_reference"] for x in self.client.get(f"{API}/marketplace/search/", {"attr_features": "titled"}).data["results"]]
        self.assertEqual(refs, [l.public_reference])

    def test_listing_types_and_prohibited_categories(self):
        self.login(self.ops)
        self.client.patch(f"{API}/admin/categories/{self.cat.id}/", {"allowed_listing_types": ["sale", "lease"]}, format="json")
        r = self.client.patch(f"{API}/admin/categories/{self.cat.id}/", {"allowed_listing_types": ["swap"]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.login(make_user())
        base = {"category": self.cat.id, "title": "Plot in town", "price": "1000",
                "description": "Plot in town near the market, good for shops."}
        self.assertEqual(self.client.post(f"{API}/my/listings/", dict(base, listing_type="hire"), format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}/my/listings/", dict(base, listing_type="sale"), format="json").status_code, 201)
        self.login(self.ops)
        self.client.patch(f"{API}/admin/categories/{self.cat.id}/", {"is_prohibited": True}, format="json")
        self.login(make_user())
        self.assertEqual(self.client.post(f"{API}/my/listings/", dict(base, listing_type="sale"), format="json").status_code, 400)

    def test_filterable_flag_controls_filter_list(self):
        f = make_field(self.cat, "tenure", "choice", choices="Freehold\nLeasehold")
        self.login(self.ops)
        self.client.patch(f"{API}/admin/category-fields/{f.id}/", {"is_filterable": False}, format="json")
        r = self.client.get(f"{API}/marketplace/categories/{self.cat.slug}/filters/")
        self.assertEqual(r.data["details"], [])

    def test_countries_regions_and_reorder(self):
        call_command("seed_countries", verbosity=0)
        self.login(self.ops)
        r = self.client.post(f"{API}/admin/locations/countries/", {"code": "KE", "name": "Kenya", "currency": "KES"})
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post(f"{API}/admin/locations/regions/", {"country": r.data["id"], "name": "Nairobi"})
        self.assertEqual(r.data["slug"], "nairobi")
        self.assertEqual({c["code"] for c in self.client.get(f"{API}/locations/countries/").data}, {"UG", "KE"})
        r = self.client.post(f"{API}/admin/categories/{self.cat.id}/fields/", {"label": "Road access", "field_type": "text"})
        self.assertTrue(r.data["is_searchable"] and r.data["is_filterable"])  # form post keeps defaults
        other = make_category("Cars")
        self.client.post(f"{API}/admin/categories/reorder/", {"order": [other.id, self.cat.id]}, format="json")
        other.refresh_from_db()
        self.assertEqual(other.sort_order, 10)

    def test_catalogue_needs_permission(self):
        self.login(make_admin("listing_moderator"))
        self.assertEqual(self.client.get(f"{API}/admin/categories/").status_code, 403)


class SettingsPolicyTests(ESOKONITestCase):
    def test_settings_change_is_audited_and_maintenance_mode(self):
        self.login(make_admin("compliance_officer"))  # can view, not change
        self.assertEqual(self.client.get(f"{API}/admin/settings/").status_code, 200)
        self.assertEqual(self.client.patch(f"{API}/admin/settings/", {"maintenance_mode": True}, format="json").status_code, 403)
        self.login(make_staff())
        r = self.client.patch(f"{API}/admin/settings/", {"maintenance_mode": True, "_reason": "Upgrade"}, format="json")
        self.assertEqual(r.status_code, 200)
        log = AdminActionLog.objects.get(action="settings.maintenance_mode")
        self.assertEqual(log.reason, "Upgrade")
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/").status_code, 503)
        self.assertEqual(self.client.get(f"{API}/platform/").status_code, 200)  # still answers
        self.login(make_staff())
        self.assertEqual(self.client.get(f"{API}/admin/dashboard/").status_code, 200)  # staff tools still work
        self.client.patch(f"{API}/admin/settings/", {"maintenance_mode": False}, format="json")
        self.logout()
        self.assertEqual(self.client.get(f"{API}/listings/").status_code, 200)

    def test_listing_days_setting(self):
        self.login(make_staff())
        self.client.patch(f"{API}/admin/settings/", {"listing_days": 14}, format="json")
        l = make_listing(make_user(), make_category(), status="published")
        self.assertLess(l.expires_at, timezone.now() + timedelta(days=15))

    def test_unknown_setting_refused(self):
        self.login(make_staff())
        self.assertEqual(self.client.patch(f"{API}/admin/settings/", {"hack": 1}, format="json").status_code, 400)

    def test_policy_publish_and_consent_on_register(self):
        self.login(make_staff())
        r = self.client.post(f"{API}/admin/policies/", {"kind": "terms", "version": "1.0", "title": "Terms",
                                                         "content": "Be honest."})
        self.client.post(f"{API}/admin/policies/{r.data['id']}/publish/")
        self.logout()
        self.assertEqual(self.client.get(f"{API}/policies/terms/").data["version"], "1.0")
        self.assertIn("terms", self.client.get(f"{API}/platform/").data["policies"])
        r = self.client.post(f"{API}/auth/register/", {
            "email": "new@example.com", "first_name": "New", "last_name": "User", "phone_number": "0772000000",
            "account_type": "individual", "password": "Str0ng-Pass!23", "password_confirm": "Str0ng-Pass!23",
            "accepted_terms": True}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        c = ConsentRecord.objects.get(user__email="new@example.com", policy_kind="terms")
        self.assertEqual(c.policy_version, "1.0")


class PrivacyTests(ESOKONITestCase):
    def test_self_export(self):
        u = self.login(make_user())
        make_listing(u, make_category(), status="published")
        r = self.client.get(f"{API}/privacy/export/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["account"]["email"], u.email)
        self.assertEqual(len(r.data["adverts"]), 1)

    def test_deletion_request_anonymises_but_keeps_invoices(self):
        call_command("billing_seed", verbosity=0)
        u = self.login(make_user(phone_number="0701999999"))
        listing = make_listing(u, make_category(), status="published", title="My old phone")
        from apps.billing.models import Invoice
        Invoice.objects.create(number="INV-X-1", user=u, description="Individual", total=10000, status="paid")
        r = self.client.post(f"{API}/privacy/requests/", {"kind": "deletion", "details": "Please delete my account"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.post(f"{API}/privacy/requests/", {"kind": "deletion"}).status_code, 400)
        self.login(make_admin("compliance_officer"))
        dr = DataRequest.objects.get()
        r = self.client.post(f"{API}/admin/data-requests/{dr.id}/complete/",
                             {"status": "completed", "response": "Your data has been removed.", "anonymise": "true"})
        self.assertEqual(r.status_code, 200, r.data)
        u.refresh_from_db()
        self.assertFalse(u.is_active)
        self.assertEqual(u.phone_number, "")
        self.assertTrue(u.email.startswith("deleted-"))
        listing.refresh_from_db()
        self.assertEqual(listing.status, "archived")
        self.assertNotEqual(listing.title, "My old phone")
        self.assertTrue(Invoice.objects.filter(number="INV-X-1").exists())  # financial record kept

    def test_incident_with_personal_data_reminds_regulator(self):
        self.login(make_admin("compliance_officer"))
        r = self.client.post(f"{API}/admin/security-incidents/", {
            "title": "Leaked spreadsheet", "severity": "high", "description": "A staff member emailed a list.",
            "detected_at": timezone.now().isoformat(), "personal_data_involved": True, "affected_users": 40})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("Personal Data Protection Office", r.data["reminder"])
        self.assertEqual(self.client.patch(f"{API}/admin/security-incidents/{r.data['id']}/", {"status": "resolved"},
                                           format="json").data["status"], "resolved")
        self.assertIsNotNone(SecurityIncident.objects.get().resolved_at)

    def test_admin_viewing_a_user_is_logged(self):
        target = make_user()
        self.login(make_admin("operations_admin"))
        self.client.get(f"{API}/admin/users/{target.id}/")
        self.assertTrue(AdminActionLog.objects.filter(action="user.viewed", target_id=str(target.id)).exists())

    def test_retention_cleanup(self):
        from apps.notifications.models import Notification
        u = make_user()
        n = Notification.objects.create(user=u, title="old", is_read=True)
        Notification.objects.filter(pk=n.pk).update(created_at=timezone.now() - timedelta(days=400))
        Notification.objects.create(user=u, title="new", is_read=True)
        call_command("admin_daily", verbosity=0)
        self.assertEqual(list(Notification.objects.values_list("title", flat=True)), ["new"])


class SearchReferenceTests(ESOKONITestCase):
    def test_reference_ending_in_s_is_found(self):
        l = make_listing(make_user(), make_category(), status="published")
        Listing.objects.filter(pk=l.pk).update(public_reference="ESK-6QT25S")
        r = self.client.get(f"{API}/marketplace/search/", {"q": "ESK-6QT25S"})
        self.assertEqual([x["public_reference"] for x in r.data["results"]], ["ESK-6QT25S"])
        from apps.listings.filters import search_words
        self.assertEqual(search_words("cows houses"), ["cow", "house"])  # plain plurals still trimmed
