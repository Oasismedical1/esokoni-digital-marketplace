from apps.core.factories import ESOKONITestCase, make_category, make_listing, make_user
from apps.messaging.models import Conversation, Message
from apps.notifications.models import Notification

from .models import Inquiry

API = "/api/v1"


class InquiryTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user()
        self.buyer = make_user(phone_number="0701000111")
        self.listing = make_listing(self.seller, make_category(), status="published")
        self.url = f"{API}/listings/{self.listing.public_reference}/inquire/"

    def test_guest_inquiry_needs_contact(self):
        r = self.client.post(self.url, {"message": "Is it still available?"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post(self.url, {"message": "Is it still available?", "buyer_name": "Okello", "buyer_phone": "0772000111"})
        self.assertEqual(r.status_code, 201, r.data)
        inq = Inquiry.objects.get()
        self.assertIsNone(inq.buyer)
        self.assertIsNone(inq.conversation)
        self.assertEqual(inq.buyer_phone, "0772000111")
        self.assertTrue(Notification.objects.filter(user=self.seller, kind="new_inquiry").exists())

    def test_cannot_inquire_on_own_or_unpublished_listing(self):
        self.login(self.seller)
        self.assertEqual(self.client.post(self.url, {"message": "Testing my own ad"}).status_code, 400)
        draft = make_listing(self.seller, make_category())
        self.login(self.buyer)
        r = self.client.post(f"{API}/listings/{draft.public_reference}/inquire/", {"message": "Hello there seller"})
        self.assertEqual(r.status_code, 404)

    def test_enquiry_opens_a_separate_conversation(self):
        self.login(self.buyer)
        r = self.client.post(self.url, {"message": "Can you take 20m?", "subject": "Price",
                                        "contact_preference": "whatsapp"})
        self.assertEqual(r.status_code, 201, r.data)
        iid = r.data["id"]
        inq = Inquiry.objects.get()
        self.assertEqual(inq.subject, "Price")
        self.assertEqual(inq.contact_preference, "whatsapp")
        self.assertIsNotNone(inq.conversation)
        self.assertEqual(Message.objects.filter(conversation=inq.conversation).count(), 1)
        # seller is told once, as a new enquiry (not also as a chat message)
        self.assertEqual(Notification.objects.filter(user=self.seller, kind="new_inquiry").count(), 1)
        self.assertFalse(Notification.objects.filter(user=self.seller, kind="new_message").exists())
        # a second message joins the same enquiry and conversation
        r = self.client.post(self.url, {"message": "Also, where can I view it?"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Inquiry.objects.count(), 1)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(len(r.data["messages"]), 2)

        self.login(self.seller)
        r = self.client.get(f"{API}/inquiries/", {"role": "selling"})
        self.assertTrue(r.data["results"][0]["unread"])
        self.assertEqual(r.data["results"][0]["contact"]["phone"], "0701000111")
        r = self.client.get(f"{API}/inquiries/{iid}/")
        self.assertEqual(r.data["status"], "read")
        r = self.client.post(f"{API}/inquiries/{iid}/messages/", {"body": "22m final. Come to Soroti."})
        self.assertEqual(r.status_code, 201)
        inq.refresh_from_db()
        self.assertEqual(inq.status, "replied")
        self.assertIsNotNone(inq.responded_at)
        self.assertTrue(Notification.objects.filter(user=self.buyer, kind="new_message").exists())

        self.login(self.buyer)
        row = self.client.get(f"{API}/inquiries/", {"role": "buying"}).data["results"][0]
        self.assertEqual(row["role"], "buyer")
        self.assertIsNone(row["contact"])
        self.assertEqual(row["conversation_id"], inq.conversation_id)

    def test_reply_through_conversation_counts_as_response(self):
        self.login(self.buyer)
        self.client.post(self.url, {"message": "Is it available?"})
        conv = Conversation.objects.get()
        self.login(self.seller)
        r = self.client.post(f"{API}/conversations/{conv.id}/messages/", {"body": "Yes it is"})
        self.assertEqual(r.status_code, 201)
        inq = Inquiry.objects.get()
        self.assertEqual(inq.status, "replied")
        self.assertIsNotNone(inq.responded_at)

    def test_outsider_cannot_read_or_reply(self):
        self.login(self.buyer)
        iid = self.client.post(self.url, {"message": "Is it available?"}).data["id"]
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/inquiries/{iid}/").status_code, 404)
        self.assertEqual(self.client.post(f"{API}/inquiries/{iid}/messages/", {"body": "hi"}).status_code, 404)

    def test_spam_close_and_archive(self):
        self.login(self.buyer)
        iid = self.client.post(self.url, {"message": "Send me money first"}).data["id"]
        self.assertEqual(self.client.post(f"{API}/inquiries/{iid}/spam/").status_code, 403)
        self.assertEqual(self.client.post(f"{API}/inquiries/{iid}/archive/").status_code, 403)
        self.login(self.seller)
        self.assertEqual(self.client.post(f"{API}/inquiries/{iid}/archive/").status_code, 200)
        self.assertEqual(self.client.get(f"{API}/inquiries/", {"role": "selling"}).data["count"], 0)
        self.assertEqual(self.client.get(f"{API}/inquiries/", {"role": "selling", "archived": "1"}).data["count"], 1)
        self.client.post(f"{API}/inquiries/{iid}/close/")
        self.assertTrue(Notification.objects.filter(user=self.buyer, title__startswith="Enquiry closed").exists())
        r = self.client.post(f"{API}/inquiries/{iid}/messages/", {"body": "hello again"})
        self.assertEqual(r.status_code, 400)

    def test_seller_reply_to_guest_returns_contact(self):
        self.client.post(self.url, {"message": "Price?", "buyer_name": "Akello", "buyer_email": "akello@example.com"})
        iid = Inquiry.objects.get().id
        self.login(self.seller)
        r = self.client.post(f"{API}/inquiries/{iid}/messages/", {"body": "It is 25m"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["contact"]["email"], "akello@example.com")

    def test_phone_preference_needs_a_number(self):
        r = self.client.post(self.url, {"message": "Call me please", "buyer_name": "X", "buyer_email": "x@example.com",
                                        "contact_preference": "phone"})
        self.assertEqual(r.status_code, 400)

    def test_blocked_buyer_cannot_enquire(self):
        from apps.buyers.models import BlockedUser
        BlockedUser.objects.create(blocker=self.seller, blocked=self.buyer)
        self.login(self.buyer)
        self.assertEqual(self.client.post(self.url, {"message": "Hello there"}).status_code, 400)
