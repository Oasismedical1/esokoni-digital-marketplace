from django.urls import path

from . import views

urlpatterns = [
    path("sellers/me/", views.me, name="seller-me"),
    path("sellers/me/avatar/", views.avatar, name="seller-avatar"),
    path("sellers/dashboard/", views.dashboard, name="seller-dashboard"),
    path("sellers/<uuid:public_id>/", views.public_profile, name="seller-public"),
    path("sellers/<uuid:public_id>/listings/", views.public_listings, name="seller-public-listings"),
]
