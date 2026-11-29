from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_admin, make_category, make_listing, make_staff, make_user

from ..models import AdvertisingEnquiry, ListingDailyStat
from ..services import bump

API = "/api/v1"


class AdvertStatsTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user(email="seller@example.com")
        self.cat = make_category("Phones")
        self.ad = make_listing(self.seller, self.cat, status="published", with_photo=True)

    def test_events_count_impressions_and_clicks_but_not_the_sellers_own(self):
        r = self.client.post(f"{API}/insights/events/", {"events": [
            {"type": "impression", "ref": self.ad.public_reference},
            {"type": "impression", "ref": self.ad.public_reference},
            {"type": "whatsapp", "ref": self.ad.public_reference},
            {"type": "nonsense", "ref": self.ad.public_reference},
            {"type": "call", "ref": "ESK-NOPE"},
        ]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["counted"], 3)
        row = ListingDailyStat.objects.get(listing=self.ad)
        self.assertEqual((row.impressions, row.whatsapp_clicks), (2, 1))
        self.login(self.seller)
        self.client.post(f"{API}/insights/events/", {"events": [{"type": "impression", "ref": self.ad.public_reference}]}, format="json")
        row.refresh_from_db()
        self.assertEqual(row.impressions, 2)

    def test_views_reveals_saves_and_enquiries_are_counted_by_django(self):
        buyer = self.login(make_user(email="buyer@example.com"))
        self.client.get(f"{API}/listings/{self.ad.public_reference}/")
        self.client.get(f"{API}/listings/{self.ad.public_reference}/contact/")
        self.client.post(f"{API}/listings/{self.ad.public_reference}/favourite/")
        self.client.post(f"{API}/listings/{self.ad.public_reference}/inquire/", {"message": "Is it still available?"}, format="json")
        row = ListingDailyStat.objects.get(listing=self.ad)
        self.assertEqual(row.views, 1)
        self.assertEqual(row.contact_reveals, 1)
        self.assertEqual(row.saves, 1)
        self.assertEqual(row.inquiries, 1)
        self.assertTrue(buyer)

    def test_seller_report_and_privacy(self):
        bump(self.ad.id, "views", 10)
        bump(self.ad.id, "impressions", 100)
        bump(self.ad.id, "call_clicks", 2)
        self.login(self.seller)
        r = self.client.get(f"{API}/insights/listings/{self.ad.public_reference}/?days=7")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["series"]), 7)
        self.assertEqual(r.data["totals"]["views"], 10)
        self.assertEqual(r.data["totals"]["click_rate"], 10.0)
        self.assertEqual(r.data["totals"]["contacts"], 2)
        s = self.client.get(f"{API}/insights/summary/").data
        self.assertEqual(s["adverts"][0]["reference"], self.ad.public_reference)
        self.login(make_user(email="other@example.com"))
        self.assertEqual(self.client.get(f"{API}/insights/listings/{self.ad.public_reference}/").status_code, 404)

    def test_promotion_before_and_after(self):
        from apps.billing.models import Promotion, PromotionType
        t = PromotionType.objects.create(code="f7", name="Featured 7", target="listing", effect="featured", price=10000, duration_days=7)
        start = timezone.now() - timedelta(days=2)
        Promotion.objects.create(type=t, buyer=self.seller, listing=self.ad, status="active", starts_at=start, ends_at=start + timedelta(days=7))
        bump(self.ad.id, "views", 4, day=timezone.localdate() - timedelta(days=5))
        bump(self.ad.id, "views", 9)
        self.login(self.seller)
        p = self.client.get(f"{API}/insights/listings/{self.ad.public_reference}/").data["promotions"][0]
        self.assertEqual(p["during"]["views"], 9)
        self.assertEqual(p["before"]["views"], 4)


class AdvertisingSalesTests(ESOKONITestCase):
    def test_enquiry_custom_invoice_and_checkout(self):
        r = self.client.post(f"{API}/advertise/", {"company": "Soroti Traders", "contact_name": "Okello", "phone": "0772000111",
                                                   "placement": "homepage", "months": 2}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        enq = AdvertisingEnquiry.objects.get()
        customer = make_user(email="traders@example.com")
        self.login(make_admin("finance_officer"))
        self.assertEqual(self.client.get(f"{API}/admin/advertising-enquiries/").status_code, 200)
        r = self.client.post(f"{API}/billing/admin/custom-invoice/", {"email": "traders@example.com", "description": "Homepage banner, 2 months",
                                                                     "amount": "300000", "enquiry": enq.id}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Decimal(r.data["total"]), Decimal("300000"))
        enq.refresh_from_db()
        self.assertEqual(enq.status, "quoted")
        self.login(customer)
        self.assertEqual(self.client.get(f"{API}/billing/invoices/{r.data['number']}/").status_code, 200)

    def test_only_finance_staff_issue_invoices(self):
        self.login(make_user())
        r = self.client.post(f"{API}/billing/admin/custom-invoice/", {"email": "x@example.com", "description": "x", "amount": 1}, format="json")
        self.assertEqual(r.status_code, 403)


class KpiAndTaxTests(ESOKONITestCase):
    def test_kpis(self):
        self.login(make_staff())
        r = self.client.get(f"{API}/admin/kpis/?month=2027-01")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["month"], "2027-01")
        self.assertIn("renewal_rate", r.data["money"])
        self.assertEqual(len(r.data["history"]), 6)

    def test_billing_info_vat(self):
        self.assertFalse(self.client.get(f"{API}/insights/billing-info/").data["vat_registered"])
        with override_settings(ESOKONI_VAT_RATE=18, ESOKONI_TIN="1000000000"):
            d = self.client.get(f"{API}/insights/billing-info/").data
            self.assertTrue(d["vat_registered"])
            from ..tax import vat_in
            self.assertEqual(vat_in(118000), Decimal("18000"))


class PricingCommandTests(ESOKONITestCase):
    def test_dry_run_then_apply(self):
        from apps.billing.models import Plan, PromotionType
        call_command("billing_apply_strategy", verbosity=0)
        self.assertFalse(PromotionType.objects.filter(code="boost-30").exists())
        call_command("billing_apply_strategy", "--apply", verbosity=0)
        self.assertEqual(PromotionType.objects.get(code="featured-30").price, Decimal("25000"))
        self.assertEqual(Plan.objects.get(code="business-premium").price, Decimal("75000"))
        call_command("billing_apply_strategy", "--apply", verbosity=0)  # safe to repeat
        self.assertEqual(Plan.objects.filter(code="business-premium").count(), 1)
