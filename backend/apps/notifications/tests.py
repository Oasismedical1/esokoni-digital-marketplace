from apps.core.factories import ESOKONITestCase, make_user

from .services import notify

API = "/api/v1"


class NotificationTests(ESOKONITestCase):
    def test_list_unread_and_mark_read(self):
        user = self.login(make_user())
        other = make_user()
        a = notify(user, "general", "Hello")
        notify(user, "general", "Second")
        notify(other, "general", "Not yours")
        self.assertEqual(self.client.get(f"{API}/notifications/unread-count/").data, {"unread": 2})
        r = self.client.get(f"{API}/notifications/")
        self.assertEqual(r.data["count"], 2)
        self.client.post(f"{API}/notifications/{a.id}/read/")
        self.assertEqual(self.client.get(f"{API}/notifications/unread-count/").data, {"unread": 1})
        self.client.post(f"{API}/notifications/read-all/")
        self.assertEqual(self.client.get(f"{API}/notifications/unread-count/").data, {"unread": 0})

    def test_cannot_read_other_users_notification(self):
        other = make_user()
        n = notify(other, "general", "Private")
        self.login(make_user())
        self.assertEqual(self.client.post(f"{API}/notifications/{n.id}/read/").status_code, 404)
