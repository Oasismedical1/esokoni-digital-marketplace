from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import MyReportViewSet, StaffReportViewSet, create_report

router = DefaultRouter()
router.register("reports/mine", MyReportViewSet, basename="my-report")
router.register("moderation/reports", StaffReportViewSet, basename="staff-report")
urlpatterns = [path("reports/", create_report, name="report-create")] + router.urls
