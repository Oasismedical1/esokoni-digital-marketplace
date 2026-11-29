from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.businesses.models import Business, BusinessMembership, BusinessStatus, MembershipRole
from apps.core.factories import ESOKONITestCase, image_file, make_category, make_listing, make_staff, make_user
from apps.listings.models import Listing
from apps.notifications.models import Notification

from .models import CreditEntry, Invoice, IPNLog, PaymentAttempt, Plan, Promotion, PromotionType, Receipt, Subscription
from .services import promotions as promo_svc
from .services import reconciliation as pay
from .services.subscriptions import credit_balance, current_plan

API = "/api/v1"
PESAPAL = dict(PESAPAL_CONSUMER_KEY="key", PESAPAL_CONSUMER_SECRET="secret", PESAPAL_IPN_ID="ipn-123",
               PESAPAL_ENV="sandbox", ESOKONI_SITE_URL="")


class FakePesapal:
    """Stands in for Pesapal's servers. Set .status_for[tracking_id] to what Pesapal would say."""

    def __init__(self):
        self.status_for = {}
        self.orders = []
        self.n = 0

    def __call__(self, method, path, payload=None, token=None):
        if path.startswith("/api/Auth/RequestToken"):
            return {"token": "tok", "status": "200", "error": None}
        if path.startswith("/api/Transactions/SubmitOrderRequest"):
            self.n += 1
            self.orders.append(payload)
            tid = f"track-{self.n}"
            return {"order_tracking_id": tid, "merchant_reference": payload["id"],
                    "redirect_url": f"https://cybqa.pesapal.com/pay/{tid}", "error": None, "status": "200"}
        if path.startswith("/api/Transactions/GetTransactionStatus"):
            tid = path.split("orderTrackingId=")[1]
            return self.status_for.get(tid, {"status_code": 0, "payment_status_description": "INVALID", "status": "200"})
        if path.startswith("/api/URLSetup/RegisterIPN"):
            return {"ipn_id": "new-ipn", "status": "200", "error": None}
        raise AssertionError(path)

    def complete(self, tid, amount, ref, currency="UGX"):
        self.status_for[tid] = {"status_code": 1, "payment_status_description": "Completed", "amount": amount,
                                "currency": currency, "merchant_reference": ref, "payment_method": "MTN",
                                "confirmation_code": "MP123", "payment_account": "2567XXXX123", "status": "200"}


@override_settings(**PESAPAL)
class BillingTestCase(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        call_command("billing_seed", verbosity=0)
        self.fake = FakePesapal()
        p = patch("apps.billing.services.pesapal._request", side_effect=self.fake)
        p.start()
        self.addCleanup(p.stop)

    def buy_plan(self, code="individual", business=None):
        data = {"plan": code}
        if business:
            data["business"] = business.id
        r = self.client.post(f"{API}/billing/subscribe/", data, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data["number"]

    def pay(self, number):
        r = self.client.post(f"{API}/billing/invoices/{number}/pay/")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def ipn(self, tid, ref):
        return self.client.post(f"{API}/billing/pesapal/ipn/", {"OrderTrackingId": tid, "OrderMerchantReference": ref,
                                                               "OrderNotificationType": "IPNCHANGE"}, format="json")


class PlanAndLimitTests(BillingTestCase):
    def test_public_plans_from_database(self):
        r = self.client.get(f"{API}/billing/plans/")
        codes = [p["code"] for p in r.data]
        self.assertIn("free", codes)
        self.assertNotIn("enterprise", codes)  # custom plan not public
        Plan.objects.filter(code="individual").update(price=12000)
        r = self.client.get(f"{API}/billing/plans/")
        self.assertEqual(Decimal(next(p for p in r.data if p["code"] == "individual")["price"]), Decimal("12000"))

    def test_free_limit_enforced_with_clear_message(self):
        seller = self.login(make_user())
        cat = make_category()
        make_listing(seller, cat, status="published")
        make_listing(seller, cat, status="pending")
        third = make_listing(seller, cat, status="draft", with_photo=True)
        r = self.client.post(f"{API}/my/listings/{third.public_reference}/submit/")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["code"], "limit_reached")
        self.assertIn("Free", r.data["detail"])
        self.assertIn("Upgrade", r.data["detail"])
        # freeing a space works
        Listing.objects.filter(seller=seller, status="published").update(status="sold")
        self.assertEqual(self.client.post(f"{API}/my/listings/{third.public_reference}/submit/").status_code, 200)

    def test_free_photo_limit(self):
        seller = self.login(make_user())
        listing = make_listing(seller, make_category())
        url = f"{API}/my/listings/{listing.public_reference}/photos/"
        for _ in range(5):
            self.assertEqual(self.client.post(url, {"image": image_file()}, format="multipart").status_code, 201)
        r = self.client.post(url, {"image": image_file()}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["code"], "photo_limit")

    def test_business_has_its_own_limit(self):
        owner = self.login(make_user())
        biz = Business.objects.create(name="Shop", owner=owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=owner, role=MembershipRole.OWNER)
        cat = make_category()
        make_listing(owner, cat, status="published")
        make_listing(owner, cat, status="published")  # personal free limit is full
        biz_ad = make_listing(owner, cat, status="draft", business=biz, with_photo=True)
        self.assertEqual(self.client.post(f"{API}/my/listings/{biz_ad.public_reference}/submit/").status_code, 200)

    def test_staff_limit(self):
        owner = self.login(make_user())
        biz = Business.objects.create(name="Shop", owner=owner, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=owner, role=MembershipRole.OWNER)
        r = self.client.post(f"{API}/businesses/{biz.id}/members/", {"email": make_user().email, "role": "viewer"}, format="json")
        self.assertEqual(r.status_code, 400)  # free package: 0 staff
        self.assertEqual(r.data["code"], "staff_limit")

    def test_no_limits_before_plans_are_set_up(self):
        Plan.objects.all().delete()
        seller = make_user()
        self.assertIsNone(current_plan(seller))


class SubscriptionPaymentTests(BillingTestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user(phone_number="0772123456"))

    def test_full_flow_invoice_pay_ipn_activate(self):
        number = self.buy_plan("individual")
        inv = Invoice.objects.get(number=number)
        self.assertTrue(number.startswith("INV-"))
        self.assertEqual(inv.total, Decimal("10000"))
        self.assertEqual(inv.currency, "UGX")
        data = self.pay(number)
        self.assertTrue(data["redirect_url"].startswith("https://cybqa.pesapal.com/"))
        order = self.fake.orders[0]
        self.assertEqual(order["amount"], 10000.0)
        self.assertEqual(order["notification_id"], "ipn-123")
        self.assertEqual(order["billing_address"]["phone_number"], "0772123456")

        # pending: nothing switched on
        self.ipn(data["order_tracking_id"], data["reference"])
        self.assertEqual(Invoice.objects.get(number=number).status, "unpaid")
        self.assertFalse(Subscription.objects.filter(status="active").exists())

        # Pesapal confirms
        self.fake.complete(data["order_tracking_id"], 10000, data["reference"])
        r = self.ipn(data["order_tracking_id"], data["reference"])
        self.assertEqual(r.data["status"], 200)
        inv.refresh_from_db()
        self.assertEqual(inv.status, "paid")
        self.assertTrue(Receipt.objects.get(invoice=inv).number.startswith("RCP-"))
        sub = Subscription.objects.get(status="active")
        self.assertEqual(sub.plan.code, "individual")
        self.assertAlmostEqual((sub.ends_at - sub.starts_at).days, 30)
        self.assertEqual(current_plan(self.seller).code, "individual")
        self.assertEqual(credit_balance(self.seller), 1)
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Payment received").exists())

        # duplicate IPN / callback: no double activation
        self.ipn(data["order_tracking_id"], data["reference"])
        self.client.get(f"{API}/billing/pesapal/callback/", {"OrderTrackingId": data["order_tracking_id"],
                                                             "OrderMerchantReference": data["reference"]})
        self.assertEqual(Subscription.objects.filter(status="active").count(), 1)
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(credit_balance(self.seller), 1)
        self.assertEqual(IPNLog.objects.count(), 3)

    def test_underpayment_or_wrong_currency_does_not_activate(self):
        number = self.buy_plan("individual")
        data = self.pay(number)
        self.fake.complete(data["order_tracking_id"], 5000, data["reference"])
        self.ipn(data["order_tracking_id"], data["reference"])
        self.assertEqual(Invoice.objects.get(number=number).status, "unpaid")
        self.assertEqual(PaymentAttempt.objects.get().status, "invalid")
        self.assertFalse(Subscription.objects.filter(status="active").exists())

    def test_failed_payment(self):
        number = self.buy_plan("individual")
        data = self.pay(number)
        self.fake.status_for[data["order_tracking_id"]] = {"status_code": 2, "payment_status_description": "Failed", "status": "200"}
        r = self.client.post(f"{API}/billing/invoices/{number}/check/")
        self.assertEqual(r.data["status"], "unpaid")
        self.assertEqual(PaymentAttempt.objects.get().status, "failed")
        # can try again with a new reference
        data2 = self.pay(number)
        self.assertNotEqual(data2["reference"], data["reference"])

    def test_renewal_extends_from_current_end(self):
        number = self.buy_plan("individual")
        d = self.pay(number)
        self.fake.complete(d["order_tracking_id"], 10000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        first_end = Subscription.objects.get(status="active").ends_at
        number2 = self.buy_plan("individual")
        d2 = self.pay(number2)
        self.fake.complete(d2["order_tracking_id"], 10000, d2["reference"])
        self.ipn(d2["order_tracking_id"], d2["reference"])
        newest = Subscription.objects.filter(status="active").order_by("-ends_at").first()
        self.assertEqual(newest.starts_at, first_end)
        self.assertEqual(credit_balance(self.seller), 2)

    def test_business_plan_needs_business_and_owner(self):
        r = self.client.post(f"{API}/billing/subscribe/", {"plan": "business"}, format="json")
        self.assertEqual(r.status_code, 400)
        other_owner = make_user()
        biz = Business.objects.create(name="Not mine", owner=other_owner, status=BusinessStatus.VERIFIED)
        r = self.client.post(f"{API}/billing/subscribe/", {"plan": "business", "business": biz.id}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_business_entitlements_stay_with_that_business(self):
        biz_a = Business.objects.create(name="Shop A", owner=self.seller, status=BusinessStatus.VERIFIED)
        biz_b = Business.objects.create(name="Shop B", owner=self.seller, status=BusinessStatus.VERIFIED)
        for b in (biz_a, biz_b):
            BusinessMembership.objects.create(business=b, user=self.seller, role=MembershipRole.OWNER)
        number = self.buy_plan("business", biz_a)
        d = self.pay(number)
        self.fake.complete(d["order_tracking_id"], 40000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        self.assertEqual(current_plan(self.seller, biz_a).code, "business")
        self.assertEqual(current_plan(self.seller, biz_b).code, "free")
        self.assertEqual(current_plan(self.seller).code, "free")
        self.assertEqual(credit_balance(self.seller, biz_a), 3)
        self.assertEqual(credit_balance(self.seller), 0)

    def test_others_cannot_see_or_pay_my_invoice(self):
        number = self.buy_plan("individual")
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/billing/invoices/{number}/").status_code, 404)
        self.assertEqual(self.client.post(f"{API}/billing/invoices/{number}/pay/").status_code, 404)

    def test_pesapal_not_configured(self):
        number = self.buy_plan("individual")
        with override_settings(PESAPAL_CONSUMER_KEY=""):
            from django.core.cache import cache
            cache.clear()
            r = self.client.post(f"{API}/billing/invoices/{number}/pay/")
        self.assertEqual(r.status_code, 400)

    def test_ipn_unknown_payment_logged(self):
        r = self.ipn("nope", "nope")
        self.assertEqual(r.data["status"], 500)
        self.assertEqual(IPNLog.objects.get().result, "unknown payment")


class ExpiryAndReminderTests(BillingTestCase):
    def make_active(self, user, days_left):
        plan = Plan.objects.get(code="individual")
        now = timezone.now()
        return Subscription.objects.create(user=user, plan=plan, status="active",
                                           starts_at=now - timedelta(days=30 - days_left), ends_at=now + timedelta(days=days_left))

    def test_reminders_once_per_stage(self):
        user = make_user()
        self.make_active(user, 6.5)
        call_command("billing_daily", verbosity=0)
        call_command("billing_daily", verbosity=0)
        self.assertEqual(Notification.objects.filter(user=user, title__contains="package ends in").count(), 1)

    def test_expiry_back_to_free_without_deleting_adverts(self):
        user = make_user()
        sub = self.make_active(user, 1)
        cat = make_category()
        ads = [make_listing(user, cat, status="published") for _ in range(5)]
        Subscription.objects.filter(pk=sub.pk).update(ends_at=timezone.now() - timedelta(minutes=1))
        call_command("billing_daily", verbosity=0)
        sub.refresh_from_db()
        self.assertEqual(sub.status, "expired")
        self.assertEqual(current_plan(user).code, "free")
        self.assertEqual(Listing.objects.filter(pk__in=[a.pk for a in ads], status="published").count(), 5)
        # but no new adverts beyond the free limit
        draft = make_listing(user, cat, status="draft", with_photo=True)
        self.login(user)
        self.assertEqual(self.client.post(f"{API}/my/listings/{draft.public_reference}/submit/").data["code"], "limit_reached")

    def test_stale_unpaid_invoice_cancelled(self):
        self.login(make_user())
        number = self.buy_plan("individual")
        Invoice.objects.filter(number=number).update(due_at=timezone.now() - timedelta(days=1))
        call_command("billing_daily", verbosity=0)
        self.assertEqual(Invoice.objects.get(number=number).status, "cancelled")
        self.assertEqual(Subscription.objects.get().status, "cancelled")


class PromotionTests(BillingTestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.listing = make_listing(self.seller, make_category(), status="published")

    def buy(self, code, **extra):
        data = {"type": code, "listing": self.listing.public_reference}
        data.update(extra)
        return self.client.post(f"{API}/billing/promotions/", data, format="json")

    def test_featured_after_payment_only_then_expires(self):
        r = self.buy("featured-7")
        self.assertEqual(r.status_code, 201, r.data)
        number = r.data["invoice"]["number"]
        self.listing.refresh_from_db()
        self.assertFalse(self.listing.is_featured)  # not before payment
        d = self.pay(number)
        self.fake.complete(d["order_tracking_id"], 5000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.is_featured)
        r = self.client.get(f"{API}/listings/{self.listing.public_reference}/")
        self.assertIn("featured", r.data["badges"])
        Promotion.objects.update(ends_at=timezone.now() - timedelta(minutes=1))
        call_command("billing_daily", verbosity=0)
        self.listing.refresh_from_db()
        self.assertFalse(self.listing.is_featured)

    def test_pay_with_credit(self):
        self.assertEqual(self.buy("featured-7", use_credit=True).status_code, 400)  # no credits
        CreditEntry.objects.create(user=self.seller, change=1, reason="test")
        r = self.buy("featured-7", use_credit=True)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIsNone(r.data["invoice"])
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.is_featured)
        self.assertEqual(credit_balance(self.seller), 0)
        self.assertEqual(self.buy("featured-14", use_credit=True).status_code, 400)  # 14-day not credit-payable

    def test_cannot_promote_others_or_unpublished(self):
        other = make_listing(make_user(), make_category(), status="published")
        self.assertEqual(self.buy("urgent-7", listing=other.public_reference).status_code, 400)
        draft = make_listing(self.seller, make_category())
        self.assertEqual(self.buy("urgent-7", listing=draft.public_reference).status_code, 400)

    def test_homepage_slots_limited(self):
        PromotionType.objects.filter(code="homepage-7").update(max_active=1)
        CreditEntry.objects.create(user=self.seller, change=5, reason="test")
        PromotionType.objects.filter(code="homepage-7").update(can_use_credit=True)
        self.assertEqual(self.buy("homepage-7", use_credit=True).status_code, 201)
        second = make_listing(self.seller, make_category(), status="published")
        r = self.buy("homepage-7", listing=second.public_reference, use_credit=True)
        self.assertEqual(r.status_code, 400)
        self.assertIn("taken", r.data["detail"])
        home = self.client.get(f"{API}/marketplace/home/").data
        self.assertEqual(home["featured"][0]["public_reference"], self.listing.public_reference)

    def test_plan_discount_on_promotions(self):
        biz = Business.objects.create(name="Shop", owner=self.seller, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=self.seller, role=MembershipRole.OWNER)
        sub = Subscription.objects.create(user=self.seller, business=biz, plan=Plan.objects.get(code="business"),
                                          status="active", starts_at=timezone.now(), ends_at=timezone.now() + timedelta(days=30))
        r = self.client.post(f"{API}/billing/promotions/", {"type": "storefront-30", "business": biz.id}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Decimal(r.data["invoice"]["discount"]), Decimal("3000"))
        self.assertEqual(Decimal(r.data["invoice"]["total"]), Decimal("27000"))

    def test_business_promotions_need_verified_business(self):
        biz = Business.objects.create(name="New Shop", owner=self.seller, status=BusinessStatus.PENDING)
        BusinessMembership.objects.create(business=biz, user=self.seller, role=MembershipRole.OWNER)
        r = self.client.post(f"{API}/billing/promotions/", {"type": "spotlight-7", "business": biz.id}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_category_sponsorship_shows_in_search(self):
        cat = self.listing.category
        biz = Business.objects.create(name="Sponsor Ltd", owner=self.seller, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=self.seller, role=MembershipRole.OWNER)
        r = self.client.post(f"{API}/billing/promotions/", {"type": "sponsor-7", "business": biz.id, "category": cat.slug}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        number = r.data["invoice"]["number"]
        d = self.pay(number)
        self.fake.complete(d["order_tracking_id"], 50000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        r = self.client.get(f"{API}/marketplace/search/", {"category": cat.slug})
        self.assertEqual(r.data["sponsor"]["business"]["name"], "Sponsor Ltd")
        # only one sponsor per category at a time
        r = self.client.post(f"{API}/billing/promotions/", {"type": "sponsor-7", "business": biz.id, "category": cat.slug}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_ad_package_grants_business_credits(self):
        biz = Business.objects.create(name="Shop", owner=self.seller, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=self.seller, role=MembershipRole.OWNER)
        r = self.client.post(f"{API}/billing/promotions/", {"type": "ad-pack-10", "business": biz.id}, format="json")
        d = self.pay(r.data["invoice"]["number"])
        self.fake.complete(d["order_tracking_id"], 40000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        self.assertEqual(credit_balance(self.seller, biz), 10)


class RefundAndAdminTests(BillingTestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        number = self.buy_plan("individual")
        d = self.pay(number)
        self.fake.complete(d["order_tracking_id"], 10000, d["reference"])
        self.ipn(d["order_tracking_id"], d["reference"])
        self.number = number
        self.d = d

    def test_reversal_from_pesapal_ends_services(self):
        self.fake.status_for[self.d["order_tracking_id"]] = {"status_code": 3, "payment_status_description": "Reversed",
                                                             "amount": 10000, "currency": "UGX", "status": "200"}
        self.ipn(self.d["order_tracking_id"], self.d["reference"])
        self.assertEqual(Invoice.objects.get(number=self.number).status, "reversed")
        self.assertEqual(current_plan(self.seller).code, "free")

    def test_staff_refund_and_dashboard(self):
        staff = self.login(make_staff())
        r = self.client.get(f"{API}/billing/admin/summary/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Decimal(r.data["revenue"]), Decimal("10000"))
        self.assertTrue(r.data["pesapal"]["configured"])
        r = self.client.post(f"{API}/billing/admin/invoices/{self.number}/refund/", {"reason": "Customer request"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "refunded")
        self.assertEqual(current_plan(self.seller).code, "free")

    def test_non_staff_blocked_from_admin(self):
        self.assertEqual(self.client.get(f"{API}/billing/admin/summary/").status_code, 403)

    def test_manual_enterprise_grant(self):
        owner = make_user()
        biz = Business.objects.create(name="Big Co", owner=owner, status=BusinessStatus.VERIFIED)
        self.login(make_staff())
        r = self.client.post(f"{API}/billing/admin/grant/", {"plan": "enterprise", "business": biz.id}, format="json")
        self.assertEqual(r.status_code, 400)  # note required
        r = self.client.post(f"{API}/billing/admin/grant/", {"plan": "enterprise", "business": biz.id,
                                                             "note": "Contract 12, paid by bank"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(current_plan(owner, biz).code, "enterprise")
        self.assertIsNone(current_plan(owner, biz).max_active_listings)

    def test_my_subscription_summary(self):
        r = self.client.get(f"{API}/billing/subscription/")
        self.assertEqual(r.data["plan"]["code"], "individual")
        self.assertFalse(r.data["on_free_plan"])
        self.assertEqual(r.data["listing_limit"], 10)
        self.assertEqual(r.data["featured_credits"], 1)

    def test_receipt_print(self):
        rnum = Receipt.objects.get().number
        r = self.client.get(f"{API}/billing/receipts/{rnum}/print/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(rnum, r.content.decode())
        self.assertIn("10,000", r.content.decode())


class PesapalClientTests(ESOKONITestCase):
    @override_settings(**PESAPAL)
    def test_register_ipn_command(self):
        fake = FakePesapal()
        with patch("apps.billing.services.pesapal._request", side_effect=fake):
            from io import StringIO
            out = StringIO()
            call_command("pesapal_register_ipn", "https://example.com/api/v1/billing/pesapal/ipn/", stdout=out)
        self.assertIn("PESAPAL_IPN_ID=new-ipn", out.getvalue())


# ---------------- Flutterwave and MTN/Airtel merchant codes ----------------

class FakeFlutterwave:
    def __init__(self):
        self.payments = []
        self.status_for = {}

    def __call__(self, method, path, payload=None):
        if path == "/payments":
            self.payments.append(payload)
            return {"status": "success", "message": "Hosted Link",
                    "data": {"link": f"https://checkout.flutterwave.com/v3/hosted/pay/{payload['tx_ref']}"}}
        if path.startswith("/transactions/verify_by_reference"):
            ref = path.split("tx_ref=")[1]
            if ref in self.status_for:
                return {"status": "success", "data": self.status_for[ref]}
            return {"status": "error", "message": "No transaction was found for this id"}
        raise AssertionError(path)

    def complete(self, ref, amount, currency="UGX"):
        self.status_for[ref] = {"id": 999, "tx_ref": ref, "flw_ref": "FLW-REF-1", "amount": amount, "currency": currency,
                                "status": "successful", "payment_type": "mobilemoneyuganda",
                                "customer": {"phone_number": "256772000111"}}


MORE = dict(FLUTTERWAVE_SECRET_KEY="FLWSECK_TEST-x", FLUTTERWAVE_SECRET_HASH="my-hash",
            ESOKONI_MOMO_CODES={"mtn": {"code": "123456", "name": "ESOKONI", "ussd": "*165*3#"},
                                "airtel": {"code": "654321", "name": "ESOKONI", "ussd": "*185*9#"}})


@override_settings(**MORE)
class OtherMethodTests(BillingTestCase):
    def setUp(self):
        super().setUp()
        self.fw = FakeFlutterwave()
        p = patch("apps.billing.services.flutterwave._request", side_effect=self.fw)
        p.start()
        self.addCleanup(p.stop)
        self.seller = self.login(make_user(phone_number="0772000111"))
        self.number = self.buy_plan("individual")

    def test_methods_listed(self):
        methods = [m["method"] for m in self.client.get(f"{API}/billing/payment-methods/").data]
        self.assertEqual(methods, ["pesapal", "flutterwave", "mtn_code", "airtel_code"])

    def test_flutterwave_checkout_webhook_and_verify(self):
        r = self.client.post(f"{API}/billing/invoices/{self.number}/pay/", {"method": "flutterwave"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("checkout.flutterwave.com", r.data["redirect_url"])
        ref = r.data["reference"]
        self.assertEqual(self.fw.payments[0]["currency"], "UGX")
        hook = f"{API}/billing/flutterwave/webhook/"
        body = {"event": "charge.completed", "data": {"tx_ref": ref, "status": "successful", "amount": 10000}}
        # forged notification (wrong hash) is refused and changes nothing
        r = self.client.post(hook, body, format="json", HTTP_VERIF_HASH="wrong")
        self.assertEqual(r.status_code, 401)
        # right hash but Flutterwave says not paid yet: the webhook body alone is not trusted
        r = self.client.post(hook, body, format="json", HTTP_VERIF_HASH="my-hash")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Invoice.objects.get(number=self.number).status, "unpaid")
        self.fw.complete(ref, 10000)
        self.client.post(hook, body, format="json", HTTP_VERIF_HASH="my-hash")
        self.assertEqual(Invoice.objects.get(number=self.number).status, "paid")
        self.assertEqual(current_plan(self.seller).code, "individual")
        # the customer's return trip is verified too, and does not double-activate
        r = self.client.get(f"{API}/billing/flutterwave/callback/", {"tx_ref": ref, "status": "successful"})
        self.assertEqual(r.data["status"], "completed")
        self.assertEqual(Subscription.objects.filter(status="active").count(), 1)

    def test_flutterwave_underpayment(self):
        r = self.client.post(f"{API}/billing/invoices/{self.number}/pay/", {"method": "flutterwave"}, format="json")
        self.fw.complete(r.data["reference"], 1000)
        self.client.post(f"{API}/billing/invoices/{self.number}/check/")
        self.assertEqual(Invoice.objects.get(number=self.number).status, "unpaid")
        self.assertEqual(PaymentAttempt.objects.get(provider="flutterwave").status, "invalid")

    def test_mtn_merchant_code_flow(self):
        r = self.client.post(f"{API}/billing/invoices/{self.number}/pay/", {"method": "mtn_code"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["merchant_code"], "123456")
        self.assertEqual(r.data["amount"], "10000")
        url = f"{API}/billing/invoices/{self.number}/submit-transaction/"
        self.assertEqual(self.client.post(url, {"method": "mtn_code", "transaction_id": "12"}).status_code, 400)
        r = self.client.post(url, {"method": "mtn_code", "transaction_id": "MP241129.1234.A56789", "phone": "0772000111"})
        self.assertEqual(r.status_code, 201, r.data)
        # nothing switches on until staff confirm
        self.assertEqual(Invoice.objects.get(number=self.number).status, "unpaid")
        self.assertEqual(current_plan(self.seller).code, "free")
        staff = self.login(make_staff())
        rows = self.client.get(f"{API}/billing/admin/merchant-payments/").data
        self.assertEqual(rows[0]["transaction_id"], "MP241129.1234.A56789")
        ref = rows[0]["reference"]
        r = self.client.post(f"{API}/billing/admin/payments/{ref}/confirm/", {"amount_received": "5000"})
        self.assertEqual(r.status_code, 400)  # less than due
        r = self.client.post(f"{API}/billing/admin/payments/{ref}/confirm/", {"amount_received": "10000"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "paid")
        self.assertEqual(current_plan(self.seller).code, "individual")
        self.assertTrue(Receipt.objects.filter(invoice__number=self.number).exists())

    def test_same_transaction_id_cannot_be_used_twice(self):
        url = f"{API}/billing/invoices/{self.number}/submit-transaction/"
        self.assertEqual(self.client.post(url, {"method": "airtel_code", "transaction_id": "AB12345678"}).status_code, 201)
        other = self.login(make_user())
        number2 = self.buy_plan("individual")
        r = self.client.post(f"{API}/billing/invoices/{number2}/submit-transaction/", {"method": "airtel_code", "transaction_id": "AB12345678"})
        self.assertEqual(r.status_code, 400)

    def test_staff_reject_tells_customer(self):
        url = f"{API}/billing/invoices/{self.number}/submit-transaction/"
        ref = self.client.post(url, {"method": "mtn_code", "transaction_id": "MP000999888"}).data["reference"]
        self.login(make_staff())
        self.assertEqual(self.client.post(f"{API}/billing/admin/payments/{ref}/reject/", {}).status_code, 400)
        r = self.client.post(f"{API}/billing/admin/payments/{ref}/reject/", {"reason": "Not on our MTN statement"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Payment not confirmed").exists())
        self.assertEqual(Invoice.objects.get(number=self.number).status, "unpaid")

    def test_disabled_method_refused(self):
        with override_settings(ESOKONI_MOMO_CODES={}):
            r = self.client.post(f"{API}/billing/invoices/{self.number}/pay/", {"method": "mtn_code"}, format="json")
        self.assertEqual(r.status_code, 400)
