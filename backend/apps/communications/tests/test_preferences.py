from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.notifications.services import notify

from ..models import CommunicationConsent, NotificationDelivery, NotificationDigest
from ..services import consent_service

API = "/api/v1"


class PreferenceTests(ESOKONITestCase):
    def table(self):
        r = self.client.get(f"{API}/communications/preferences/")
        return {row["category"]: row["channels"] for row in r.data["preferences"]}

    def test_matrix_defaults_and_locks(self):
        self.login(make_user())
        t = self.table()
        self.assertTrue(t["account_security"]["email"]["locked"])
        self.assertFalse(t["adverts"]["sms"]["available"])
        self.assertFalse(t["marketing"]["email"]["enabled"])
        self.assertTrue(t["enquiries"]["push"]["enabled"])

    def test_update_and_effect(self):
        u = self.login(make_user())
        r = self.client.patch(f"{API}/communications/preferences/", {"preferences": {"enquiries": {"email": False}}},
                              format="json")
        self.assertEqual(r.status_code, 200)
        notify(u, "new_inquiry", "New enquiry")
        self.assertFalse(NotificationDelivery.objects.filter(channel="email").exists())
        r = self.client.post(f"{API}/communications/preferences/update/",
                             {"account_security": {"email": False}}, format="json")
        self.assertEqual(r.status_code, 400)  # essential
        r = self.client.patch(f"{API}/communications/preferences/", {"adverts": {"sms": True}}, format="json")
        self.assertEqual(r.status_code, 400)  # not offered

    def test_sms_needs_verified_phone(self):
        u = self.login(make_user())
        self.client.patch(f"{API}/communications/preferences/", {"enquiries": {"sms": True}}, format="json")
        notify(u, "new_inquiry", "One")
        self.assertFalse(NotificationDelivery.objects.filter(channel="sms").exists())
        u.phone_verified = True
        u.save()
        notify(u, "new_inquiry", "Two")
        self.assertTrue(NotificationDelivery.objects.filter(channel="sms").exists())


@override_settings(COMMS_WHATSAPP_PROVIDER="console")
class ConsentTests(ESOKONITestCase):
    def test_whatsapp_only_after_opt_in_and_stops_on_withdraw(self):
        u = self.login(make_user())
        notify(u, "new_inquiry", "Before opt-in")
        self.assertFalse(NotificationDelivery.objects.filter(channel="whatsapp").exists())
        r = self.client.post(f"{API}/communications/consents/", {"channel": "whatsapp", "purpose": "service", "granted": True})
        self.assertTrue(r.data["current"]["whatsapp"]["service"])
        notify(u, "new_inquiry", "After opt-in")
        self.assertEqual(NotificationDelivery.objects.filter(channel="whatsapp").count(), 1)
        self.client.post(f"{API}/communications/consents/withdraw/", {"channel": "whatsapp", "purpose": "service"})
        notify(u, "new_inquiry", "After withdrawal")
        self.assertEqual(NotificationDelivery.objects.filter(channel="whatsapp").count(), 1)
        self.assertEqual(CommunicationConsent.objects.filter(user=u).count(), 2)  # history kept

    def test_marketing_needs_consent_and_withdraw_all(self):
        u = self.login(make_user())
        self.client.patch(f"{API}/communications/preferences/", {"marketing": {"in_app": True, "email": True}}, format="json")
        notify(u, "marketing", "Offer")
        self.assertFalse(NotificationDelivery.objects.filter(channel="email").exists())  # no consent yet
        consent_service.record(u, "email", "marketing", True)
        notify(u, "marketing", "Offer 2")
        self.assertTrue(NotificationDelivery.objects.filter(channel="email").exists())
        r = self.client.post(f"{API}/communications/consents/withdraw/", {"purpose": "marketing"})
        self.assertEqual(r.data["withdrawn"], 1)
        self.assertFalse(consent_service.has_consent(u, "email", "marketing"))

    def test_consent_history_cannot_be_edited(self):
        c = consent_service.record(make_user(), "sms", "marketing", True)
        c.granted = False
        with self.assertRaises(ValueError):
            c.save()


class SavedSearchAlertTests(ESOKONITestCase):
    def test_daily_digest_once_per_day(self):
        buyer = self.login(make_user())
        cat = make_category("Land")
        from apps.favourites.models import SavedSearch
        s = SavedSearch.objects.create(user=buyer, name="Land in Soroti", params={"category": cat.slug})
        r = self.client.patch(f"{API}/communications/saved-search-alerts/{s.id}/",
                              {"frequency": "daily", "channels": ["email"]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.client.patch(f"{API}/communications/saved-search-alerts/{s.id}/", {"channels": ["sms"]},
                                           format="json").status_code, 400)
        SavedSearch.objects.filter(pk=s.pk).update(created_at=timezone.now() - timedelta(days=2))
        make_listing(make_user(), cat, status="published", title="Plot A")
        make_listing(make_user(), cat, status="published", title="Plot B")
        from apps.favourites.alerts import run_saved_search_alerts
        self.assertEqual(run_saved_search_alerts(), 1)
        d = NotificationDigest.objects.get()
        self.assertEqual((d.frequency, d.item_count), ("daily", 2))
        make_listing(make_user(), cat, status="published", title="Plot C")
        self.assertEqual(run_saved_search_alerts(), 0)  # next digest tomorrow
        self.assertEqual(run_saved_search_alerts(now=timezone.now() + timedelta(days=1)), 1)
        self.assertFalse(NotificationDelivery.objects.filter(channel="push").exists())  # email only, as chosen
