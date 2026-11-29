from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from apps.core.factories import ESOKONITestCase, image_file, make_admin, make_category, make_listing, make_user

from . import services
from .models import ListingVideo

API = "/api/v1"
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200


def video(name="clip.mp4", data=MP4):
    return SimpleUploadedFile(name, data, content_type="video/mp4")


class VideoTests(ESOKONITestCase):
    def setUp(self):
        super().setUp()
        self.seller = self.login(make_user())
        self.listing = make_listing(self.seller, make_category(), status="pending")
        self.url = f"{API}/my/listings/{self.listing.public_reference}/videos/"

    def test_upload_checks_and_limit(self):
        r = self.client.post(self.url, {"file": video("fake.mp4", image_file().read())}, format="multipart")
        self.assertEqual(r.status_code, 400)  # a picture renamed .mp4
        r = self.client.post(self.url, {"file": video("notes.txt")}, format="multipart")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(self.url, {"file": video()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["status"], "pending")
        self.assertEqual(self.client.post(self.url, {"url": "https://youtu.be/dQw4w9WgXcQ"}).data["code"], "video_limit")
        with override_settings(ESOKONI_MAX_VIDEO_MB=0):
            ListingVideo.objects.all().delete()
            self.assertEqual(self.client.post(self.url, {"file": video()}, format="multipart").status_code, 400)

    def test_youtube_link_goes_live_with_the_advert(self):
        r = self.client.post(self.url, {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5"})
        self.assertEqual(r.data["embed_url"], "https://www.youtube.com/embed/dQw4w9WgXcQ")
        self.assertEqual(self.client.post(self.url, {"url": "https://example.com/v.mp4"}).status_code, 400)
        public = f"{API}/listings/{self.listing.public_reference}/"
        services.approve(self.listing, make_admin("listing_moderator"))
        self.logout()
        self.assertEqual(len(self.client.get(public).data["videos"]), 1)

    def test_video_added_to_live_advert_waits_for_review(self):
        live = make_listing(self.seller, make_category(), status="published")
        url = f"{API}/my/listings/{live.public_reference}/videos/"
        vid = self.client.post(url, {"file": video()}, format="multipart").data["id"]
        self.assertEqual(self.client.get(f"{API}/listings/{live.public_reference}/").data["videos"], [])
        self.assertEqual(len(self.client.get(f"{API}/my/listings/{live.public_reference}/").data["videos"]), 1)
        self.login(make_admin("listing_moderator"))
        q = self.client.get(f"{API}/moderation/videos/").data
        self.assertEqual([v["id"] for v in q], [vid])
        review = f"{API}/moderation/videos/{vid}/review/"
        self.assertEqual(self.client.post(review, {"action": "reject"}).status_code, 400)  # needs a reason
        self.assertEqual(self.client.post(review, {"action": "approve"}).data["status"], "approved")
        self.logout()
        self.assertEqual(len(self.client.get(f"{API}/listings/{live.public_reference}/").data["videos"]), 1)

    def test_only_owner(self):
        self.login(make_user())
        self.assertEqual(self.client.post(self.url, {"file": video()}, format="multipart").status_code, 404)
