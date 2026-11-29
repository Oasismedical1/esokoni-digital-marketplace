import re
from datetime import timedelta

from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.notifications.models import Notification
from apps.notifications.services import notify

from ..models import NotificationDelivery, NotificationEvent
from ..providers import base

API = "/api/v1"


def outbox():
    call_command("process_outbox", verbosity=0)


class NotifyAndDeliverTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        base.OUTBOX.clear()

    def test_channels_follow_category_defaults(self):
        u = make_user()
        notify(u, "payment_confirmed", "Payment received - INV-1", "Thank you", "/billing/invoices/INV-1")
        notify(u, "new_message", "New message", "Hello", "/conversations/1")
        self.assertEqual(Notification.objects.filter(user=u).count(), 2)
        self.assertEqual(list(NotificationDelivery.objects.values_list("channel", flat=True)), ["email"])
        d = NotificationDelivery.objects.get()
        self.assertEqual(d.status, "pending")  # nothing is sent inside the request
        outbox()
        d.refresh_from_db()
        self.assertEqual(d.status, "sent")  # accepted - NOT "delivered"
        self.assertIsNone(d.delivered_at)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertIn("Payment received", m.subject)
        self.assertIn("Thank you", m.body)  # plain-text part
        self.assertIn("<html", m.alternatives[0][0])  # HTML part
        self.assertTrue(d.destination.endswith("@example.com") and "***" in d.destination)

    def test_duplicate_events_are_ignored(self):
        u = make_user()
        self.assertIsNotNone(notify(u, "listing_expiring", "Soon", dedupe_key="k1"))
        self.assertIsNone(notify(u, "listing_expiring", "Soon", dedupe_key="k1"))
        self.assertEqual(Notification.objects.filter(user=u).count(), 1)
        self.assertEqual(NotificationEvent.objects.filter(key="k1").count(), 1)

    def test_expiry_reminders_seven_and_three_days_once_each(self):
        seller = make_user()
        listing = make_listing(seller, make_category(), status="published")
        from apps.listings import services
        from apps.listings.models import Listing
        ends = timezone.now() + timedelta(days=6)
        Listing.objects.filter(pk=listing.pk).update(expires_at=ends)
        self.assertEqual(services.remind_expiring(), 1)            # 7-day reminder
        self.assertEqual(services.remind_expiring(), 0)            # not again
        later = ends - timedelta(days=2, hours=12)
        self.assertEqual(services.remind_expiring(now=later), 1)   # 3-day reminder
        self.assertEqual(services.remind_expiring(now=later), 0)
        self.assertEqual(Notification.objects.filter(user=seller, kind="listing_expiring").count(), 2)

    def test_push_goes_to_registered_devices_with_deep_link(self):
        u = self.login(make_user())
        r = self.client.post(f"{API}/communications/devices/register/", {"token": "tok-1", "platform": "android"})
        self.assertEqual(r.status_code, 201)
        notify(u, "new_inquiry", "New enquiry about Toyota Premio 2015", "Is it available?", "/inquiries/5")
        outbox()
        push = [m for m in base.OUTBOX if m.channel == "push"]
        self.assertEqual(len(push), 1)
        self.assertEqual(push[0].to, ["tok-1"])
        self.assertEqual(push[0].data["link"], "/inquiries/5")
        self.client.post(f"{API}/communications/devices/unregister/", {"token": "tok-1"})
        notify(u, "new_inquiry", "Another enquiry", "", "/inquiries/6")
        self.assertFalse(NotificationDelivery.objects.filter(channel="push", notification__title="Another enquiry").exists())

    def test_suspended_user_only_gets_security_messages(self):
        u = make_user(is_active=False)
        notify(u, "payment_confirmed", "Paid")
        notify(u, "security", "Your account has been suspended")
        self.assertEqual(list(NotificationDelivery.objects.values_list("event__event_type", flat=True)), ["security"])


class NotificationCentreTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.u = self.login(make_user())
        self.a = notify(self.u, "listing_approved", "Advertisement approved", "Your Toyota Premio is live", "/listings/ESK-1")
        self.b = notify(self.u, "new_inquiry", "New buyer enquiry", "About your plot", "/inquiries/2")
        self.c = notify(self.u, "subscription_renewal", "Subscription reminder", "Ends soon", "/billing/subscription")
        notify(make_user(), "general", "Someone else's")

    def test_list_filter_search_and_counts(self):
        r = self.client.get(f"{API}/communications/notifications/")
        self.assertEqual(r.data["count"], 3)
        self.assertEqual(r.data["unread"], 3)
        r = self.client.get(f"{API}/communications/notifications/", {"category": "payments"})
        self.assertEqual([x["id"] for x in r.data["results"]], [self.c.id])
        self.assertEqual(r.data["results"][0]["target"], {"type": "billing", "id": "subscription"})
        r = self.client.get(f"{API}/communications/notifications/", {"q": "toyota"})
        self.assertEqual([x["id"] for x in r.data["results"]], [self.a.id])
        c = self.client.get(f"{API}/communications/notifications/unread-count/").data
        self.assertEqual(c["menu"]["messages"], 1)
        self.assertEqual(c["menu"]["adverts"], 1)

    def test_mark_read_archive_delete(self):
        r = self.client.post(f"{API}/communications/notifications/mark-read/", {"ids": [self.a.id]}, format="json")
        self.assertEqual(r.data["unread"], 2)
        r = self.client.post(f"{API}/communications/notifications/mark-all-read/", {"category": "messages"}, format="json")
        self.assertEqual(r.data["unread"], 1)
        self.client.post(f"{API}/communications/notifications/archive/", {"ids": [self.a.id]}, format="json")
        self.assertEqual(self.client.get(f"{API}/communications/notifications/").data["count"], 2)
        self.assertEqual(self.client.get(f"{API}/communications/notifications/", {"archived": "1"}).data["count"], 1)
        self.assertEqual(self.client.delete(f"{API}/communications/notifications/{self.b.id}/").status_code, 204)
        other = Notification.objects.exclude(user=self.u).first()
        self.assertEqual(self.client.get(f"{API}/communications/notifications/{other.id}/").status_code, 404)


class AccountFlowTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        base.OUTBOX.clear()

    def code_from_mail(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def test_welcome_and_email_verification(self):
        r = self.client.post(f"{API}/auth/register/", {
            "email": "akello@example.com", "first_name": "Akello", "last_name": "Grace", "phone_number": "0772000111",
            "account_type": "individual", "password": "Str0ng-Pass!23", "password_confirm": "Str0ng-Pass!23",
            "accepted_terms": True}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        u = Notification.objects.get(kind="welcome").user
        outbox()
        self.assertIn("Welcome to ESOKONI", mail.outbox[-1].subject)
        code = self.code_from_mail()
        from ..models import NotificationEvent
        self.assertEqual(NotificationEvent.objects.get(event_type="welcome").payload["code"], "***")  # wiped
        self.login(u)
        self.assertEqual(self.client.post(f"{API}/auth/verify-email/confirm/", {"code": "000000" if code != "000000" else "111111"}).status_code, 400)
        r = self.client.post(f"{API}/auth/verify-email/confirm/", {"code": code})
        self.assertEqual(r.status_code, 200, r.data)
        u.refresh_from_db()
        self.assertTrue(u.email_verified)

    def test_phone_otp_with_cooldown(self):
        u = self.login(make_user(phone_number="0772555666"))
        r = self.client.post(f"{API}/auth/verify-phone/request/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.client.post(f"{API}/auth/verify-phone/request/").status_code, 429)  # wait a minute
        outbox()
        sms = [m for m in base.OUTBOX if m.channel == "sms"][-1]
        self.assertEqual(sms.to, "+256772555666")
        code = re.search(r"\d{6}", sms.text).group(0)
        r = self.client.post(f"{API}/auth/verify-phone/confirm/", {"code": code})
        self.assertEqual(r.status_code, 200, r.data)
        u.refresh_from_db()
        self.assertTrue(u.phone_verified)

    def test_wrong_code_limit(self):
        u = self.login(make_user())
        self.client.post(f"{API}/auth/verify-phone/request/")
        for _ in range(5):
            self.client.post(f"{API}/auth/verify-phone/confirm/", {"code": "abcdef"})
        r = self.client.post(f"{API}/auth/verify-phone/confirm/", {"code": "abcdef"})
        self.assertIn("Too many", r.data["detail"])

    def test_password_reset_does_not_reveal_accounts(self):
        u = make_user(email="reset@example.com")
        a = self.client.post(f"{API}/auth/password-reset/request/", {"email": "reset@example.com"})
        b = self.client.post(f"{API}/auth/password-reset/request/", {"email": "nobody@example.com"})
        self.assertEqual((a.status_code, a.data), (b.status_code, b.data))
        outbox()
        code = self.code_from_mail()
        r = self.client.post(f"{API}/auth/password-reset/confirm/", {
            "email": "reset@example.com", "code": code, "new_password": "N3w-Secret!pass",
            "new_password_confirm": "N3w-Secret!pass"})
        self.assertEqual(r.status_code, 200, r.data)
        u.refresh_from_db()
        self.assertTrue(u.check_password("N3w-Secret!pass"))
        self.assertTrue(Notification.objects.filter(user=u, kind="security", title="Your password was reset").exists())
        r = self.client.post(f"{API}/auth/password-reset/confirm/", {
            "email": "reset@example.com", "code": code, "new_password": "An0ther-pass!x", "new_password_confirm": "An0ther-pass!x"})
        self.assertEqual(r.status_code, 400)  # a code works once

    def test_new_device_sign_in_alert(self):
        make_user(email="dev@example.com")
        login = lambda ua: self.client.post(f"{API}/auth/login/", {"email": "dev@example.com", "password": "Str0ng-Pass!23"},
                                            HTTP_USER_AGENT=ua)
        login("Mozilla/5.0 (Windows NT 10.0) Chrome/120")
        login("Mozilla/5.0 (Windows NT 10.0) Chrome/120")
        self.assertFalse(Notification.objects.filter(title__startswith="New sign-in").exists())
        login("Mozilla/5.0 (Linux; Android 14) Chrome/120 Mobile")
        n = Notification.objects.get(title__startswith="New sign-in")
        self.assertIn("Android", n.body)
