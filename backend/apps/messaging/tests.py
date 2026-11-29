from apps.buyers.models import BlockedUser
from apps.businesses.models import Business, BusinessMembership, BusinessStatus, MembershipRole
from apps.core.factories import ESOKONITestCase, image_file, make_category, make_listing, make_user

from .models import Conversation

API = "/api/v1"


class MessagingTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = make_user()
        self.buyer = make_user()
        self.listing = make_listing(self.seller, make_category(), status="published")

    def start(self, body="Hello, is it available?"):
        self.login(self.buyer)
        return self.client.post(f"{API}/conversations/start/", {"listing": self.listing.public_reference, "body": body})

    def test_start_send_read_and_unread(self):
        r = self.start()
        self.assertEqual(r.status_code, 201, r.data)
        cid = r.data["id"]
        self.assertEqual(self.start().status_code, 200)  # same conversation again
        self.assertEqual(Conversation.objects.count(), 1)
        self.login(self.seller)
        self.assertEqual(self.client.get(f"{API}/conversations/unread-count/").data, {"unread": 1})
        r = self.client.get(f"{API}/conversations/{cid}/")
        self.assertEqual(len(r.data["messages"]), 2)
        self.assertEqual(self.client.get(f"{API}/conversations/unread-count/").data, {"unread": 0})
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"body": "Yes, come tomorrow"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["mine"])
        self.login(self.buyer)
        row = self.client.get(f"{API}/conversations/").data["results"][0]
        self.assertTrue(row["unread"])
        self.assertEqual(row["role"], "buyer")

    def test_photo_message_is_checked(self):
        cid = self.start().data["id"]
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"image": image_file()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data["images"]), 1)
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"image": bad}, format="multipart")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"body": ""})
        self.assertEqual(r.status_code, 400)

    def test_outsiders_cannot_see_conversation(self):
        cid = self.start().data["id"]
        self.login(make_user())
        self.assertEqual(self.client.get(f"{API}/conversations/{cid}/").status_code, 404)
        self.assertEqual(self.client.post(f"{API}/conversations/{cid}/messages/", {"body": "hi"}).status_code, 404)
        self.logout()
        self.assertEqual(self.client.get(f"{API}/conversations/").status_code, 401)

    def test_cannot_message_own_advert(self):
        self.login(self.seller)
        r = self.client.post(f"{API}/conversations/start/", {"listing": self.listing.public_reference})
        self.assertEqual(r.status_code, 400)

    def test_blocking_stops_messages(self):
        cid = self.start().data["id"]
        BlockedUser.objects.create(blocker=self.seller, blocked=self.buyer)
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"body": "Hello?"})
        self.assertEqual(r.status_code, 400)

    def test_archive(self):
        cid = self.start().data["id"]
        self.client.post(f"{API}/conversations/{cid}/archive/")
        self.assertEqual(self.client.get(f"{API}/conversations/").data["count"], 0)
        self.assertEqual(self.client.get(f"{API}/conversations/", {"archived": "1"}).data["count"], 1)
        # a new message brings it back
        self.login(self.seller)
        self.client.post(f"{API}/conversations/{cid}/messages/", {"body": "Still interested?"})
        self.login(self.buyer)
        self.assertEqual(self.client.get(f"{API}/conversations/").data["count"], 1)

    def test_business_staff_can_answer_business_conversations(self):
        biz = Business.objects.create(name="Teso Electronics", owner=self.seller, status=BusinessStatus.VERIFIED)
        BusinessMembership.objects.create(business=biz, user=self.seller, role=MembershipRole.OWNER)
        clerk = make_user()
        BusinessMembership.objects.create(business=biz, user=clerk, role=MembershipRole.LISTING_MANAGER)
        self.listing.business = biz
        self.listing.save()
        cid = self.start().data["id"]
        self.login(clerk)
        r = self.client.post(f"{API}/conversations/{cid}/messages/", {"body": "Hello from the shop"})
        self.assertEqual(r.status_code, 201)
        self.login(self.buyer)
        r = self.client.get(f"{API}/conversations/{cid}/")
        self.assertEqual(r.data["other_party"]["name"], "Teso Electronics")
