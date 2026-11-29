from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import InquiryViewSet, create_inquiry

router = DefaultRouter()
router.register("inquiries", InquiryViewSet, basename="inquiry")
urlpatterns = [
    path("listings/<str:public_reference>/inquire/", create_inquiry, name="listing-inquire"),
] + router.urls
