"""Mounted at /api/v1/ (config/urls.py)."""
from django.urls import path

from . import views

urlpatterns = [
    path("insights/events/", views.events, name="insights-events"),
    path("insights/listings/<str:ref>/", views.listing_insights, name="insights-listing"),
    path("insights/summary/", views.summary, name="insights-summary"),
    path("insights/billing-info/", views.billing_info, name="insights-billing-info"),
    path("advertise/", views.advertise, name="advertise"),
    path("admin/advertising-enquiries/", views.admin_enquiries, name="admin-advertising-enquiries"),
    path("admin/advertising-enquiries/<int:pk>/", views.admin_enquiry_detail, name="admin-advertising-enquiry"),
    path("billing/admin/custom-invoice/", views.custom_invoice, name="billing-admin-custom-invoice"),
    path("admin/insights/banners/<int:pk>/", views.banner_report, name="admin-banner-report"),
    path("admin/kpis/", views.admin_kpis, name="admin-kpis"),
]
