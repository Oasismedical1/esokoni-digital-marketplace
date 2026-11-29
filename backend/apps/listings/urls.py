from rest_framework.routers import DefaultRouter

from .views import ModerationViewSet, MyListingViewSet, PublicListingViewSet

router = DefaultRouter()
router.register("listings", PublicListingViewSet, basename="listing")
router.register("my/listings", MyListingViewSet, basename="my-listing")
router.register("moderation/listings", ModerationViewSet, basename="moderation-listing")
from django.urls import path

from . import videos

urlpatterns = router.urls + [
    path("my/listings/<str:ref>/videos/", videos.my_videos, name="my-listing-videos"),
    path("my/listings/<str:ref>/videos/<int:pk>/", videos.my_video_detail, name="my-listing-video"),
    path("moderation/videos/", videos.moderation_queue, name="moderation-videos"),
    path("moderation/videos/<int:pk>/review/", videos.review, name="moderation-video-review"),
]
