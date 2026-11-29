import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_admin, make_user
from apps.notifications.models import Notification
from apps.notifications.services import notify

from ..models import CommunicationConsent, MessageLog, NotificationDelivery
from ..providers.base import Provider, Result
from ..services import consent_service, delivery_service

API = "/api/v1"


class FlakyProvider(Provider):
    name = "flaky"

    def __init__(self, results):
        self.results = list(results)
        self.calls = 0

    def send(self, message):
        self.calls += 1
        return self.results.pop(0) if self.results else Result(ok=True, message_id="ok-1")


class RetryTests(ESOKONITestCase):
    def make(self):
        u = make_user()
        notify(u, "payment_confirmed", "Paid")
        return NotificationDelivery.objects.get(user=u, channel="email")

    def test_temporary_failure_backs_off_then_succeeds(self):
        d = self.make()
        fake = FlakyProvider([Result(ok=False, temporary=True, error="network: timeout")])
        with patch("apps.communications.services.delivery_service.get_provider", return_value=fake):
            delivery_service.deliver(d.pk)
            d.refresh_from_db()
            self.assertEqual((d.status, d.attempts), ("retrying", 1))
            self.assertGreater(d.next_attempt_at, timezone.now() + timedelta(seconds=50))
            self.assertIsNone(delivery_service.deliver(d.pk))  # not due yet: nothing sent twice
            NotificationDelivery.objects.filter(pk=d.pk).update(next_attempt_at=timezone.now())
            delivery_service.process_due()
        d.refresh_from_db()
        self.assertEqual((d.status, d.attempts, d.provider_message_id), ("sent", 2, "ok-1"))
        self.assertEqual(fake.calls, 2)
        self.assertEqual(MessageLog.objects.filter(delivery=d).count(), 2)

    def test_permanent_failure_and_attempt_limit(self):
        d = self.make()
        fake = FlakyProvider([Result(ok=False, temporary=False, error="address refused")])
        with patch("apps.communications.services.delivery_service.get_provider", return_value=fake):
            delivery_service.deliver(d.pk)
        d.refresh_from_db()
        self.assertEqual(d.status, "failed")
        d2 = self.make()
        NotificationDelivery.objects.filter(pk=d2.pk).update(max_attempts=2)
        fake = FlakyProvider([Result(ok=False, temporary=True, error="t")] * 3)
        with patch("apps.communications.services.delivery_service.get_provider", return_value=fake):
            delivery_service.deliver(d2.pk)
            NotificationDelivery.objects.filter(pk=d2.pk).update(next_attempt_at=timezone.now())
            delivery_service.deliver(d2.pk)
        d2.refresh_from_db()
        self.assertEqual((d2.status, d2.attempts), ("failed", 2))

    def test_stuck_sending_is_rescued(self):
        d = self.make()
        NotificationDelivery.objects.filter(pk=d.pk).update(status="sending", locked_at=timezone.now() - timedelta(hours=1))
        r = delivery_service.process_due()
        self.assertEqual(r["rescued"], 1)
        d.refresh_from_db()
        self.assertEqual(d.status, "sent")

    def test_staff_monitoring_and_retry(self):
        d = self.make()
        NotificationDelivery.objects.filter(pk=d.pk).update(status="failed", last_error="HTTP 500")
        self.login(make_admin("support_officer"))
        r = self.client.get(f"{API}/communications/admin/failed-deliveries/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["results"][0]["id"], d.pk)
        self.assertEqual(self.client.post(f"{API}/communications/admin/deliveries/{d.pk}/retry/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}/communications/admin/provider-status/").status_code, 200)
        self.login(make_admin("operations_admin"))
        r = self.client.post(f"{API}/communications/admin/deliveries/{d.pk}/retry/")
        self.assertEqual(r.data["status"], "retrying")
        delivery_service.process_due()
        d.refresh_from_db()
        self.assertEqual(d.status, "sent")
        a = self.client.get(f"{API}/communications/admin/analytics/").data
        email = next(c for c in a["channels"] if c["channel"] == "email")
        self.assertEqual(email["total"], 1)
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/communications/admin/delivery-logs/").status_code, 403)

    def test_provider_switch_off_and_no_secrets_in_options(self):
        self.login(make_admin("operations_admin"))
        r = self.client.patch(f"{API}/communications/admin/providers/sms/", {"options": {"api_key": "x"}}, format="json")
        self.assertEqual(r.status_code, 400)
        self.client.patch(f"{API}/communications/admin/providers/email/", {"is_enabled": False}, format="json")
        notify(make_user(), "payment_confirmed", "Paid")
        self.assertFalse(NotificationDelivery.objects.exists())


@override_settings(COMMS_WEBHOOK_TOKEN="hook-secret", WHATSAPP_APP_SECRET="app-secret", WHATSAPP_VERIFY_TOKEN="verify-me")
class WebhookTests(ESOKONITestCase):
    def sent_sms(self):
        u = make_user(phone_verified=True)
        from ..models import CommunicationPreference
        CommunicationPreference.objects.create(user=u, category="payments", channel="sms", enabled=True)
        notify(u, "payment_confirmed", "Paid")
        d = NotificationDelivery.objects.get(channel="sms")
        delivery_service.deliver(d.pk)
        d.refresh_from_db()
        return d

    def test_sms_delivery_report_needs_token(self):
        d = self.sent_sms()
        url = f"{API}/communications/webhooks/sms/africastalking/"
        self.assertEqual(self.client.post(url, {"id": d.provider_message_id, "status": "Success"}).status_code, 403)
        self.client.post(url + "?token=hook-secret", {"id": d.provider_message_id, "status": "Success"})
        d.refresh_from_db()
        self.assertEqual(d.status, "delivered")
        self.assertIsNotNone(d.delivered_at)
        self.client.post(url + "?token=hook-secret", {"id": d.provider_message_id, "status": "Sent"})
        d.refresh_from_db()
        self.assertEqual(d.status, "delivered")  # never moves backwards

    def test_email_bounce(self):
        notify(make_user(), "payment_confirmed", "Paid")
        d = NotificationDelivery.objects.get()
        delivery_service.deliver(d.pk)
        d.refresh_from_db()
        r = self.client.post(f"{API}/communications/webhooks/email/?token=hook-secret",
                             {"message_id": f"<{d.provider_message_id}>", "event": "bounced", "reason": "mailbox full"},
                             format="json")
        self.assertEqual(r.status_code, 200)
        d.refresh_from_db()
        self.assertEqual(d.status, "failed")

    def whatsapp_post(self, data, secret="app-secret"):
        body = json.dumps(data).encode()
        sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.post(f"{API}/communications/webhooks/whatsapp/", data=body, content_type="application/json",
                                HTTP_X_HUB_SIGNATURE_256=sig)

    def test_whatsapp_verification_signature_and_stop(self):
        r = self.client.get(f"{API}/communications/webhooks/whatsapp/",
                            {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"})
        self.assertEqual(r.content, b"42")
        u = make_user(phone_number="0772999888")
        consent_service.record(u, "whatsapp", "service", True)
        msg = {"entry": [{"changes": [{"value": {"messages": [{"from": "256772999888", "id": "wamid.1",
                                                                 "text": {"body": "STOP"}}]}}]}]}
        self.assertEqual(self.whatsapp_post(msg, secret="wrong").status_code, 403)
        self.assertEqual(self.whatsapp_post(msg).status_code, 200)
        self.assertFalse(consent_service.has_consent(u, "whatsapp", "service"))
        self.assertEqual(CommunicationConsent.objects.filter(user=u, source="reply_stop").count(), 1)


class PaymentNotificationTests(ESOKONITestCase):
    """8.6 critical rule: a browser redirect alone never says 'payment received'."""

    def test_only_verified_payment_notifies(self):
        from django.core.management import call_command
        from apps.billing.tests import PESAPAL, FakePesapal  # reuse the fake Pesapal
        call_command("billing_seed", verbosity=0)
        fake = FakePesapal()
        with override_settings(**PESAPAL), patch("apps.billing.services.pesapal._request", side_effect=fake):
            self.login(make_user())
            number = self.client.post(f"{API}/billing/subscribe/", {"plan": "individual"}, format="json").data["number"]
            self.assertTrue(Notification.objects.filter(kind="invoice_issued").exists())
            pay = self.client.post(f"{API}/billing/invoices/{number}/pay/").data
            self.client.get(f"{API}/billing/pesapal/callback/", {"OrderTrackingId": pay["order_tracking_id"],
                                                                 "OrderMerchantReference": pay["reference"]})
            self.assertFalse(Notification.objects.filter(kind="payment_confirmed").exists())
            fake.complete(pay["order_tracking_id"], 10000, pay["reference"])
            self.client.post(f"{API}/billing/pesapal/ipn/", {"OrderTrackingId": pay["order_tracking_id"],
                                                             "OrderMerchantReference": pay["reference"],
                                                             "OrderNotificationType": "IPNCHANGE"}, format="json")
            self.assertTrue(Notification.objects.filter(kind="payment_confirmed").exists())
            self.assertTrue(Notification.objects.filter(kind="subscription_activated").exists())
