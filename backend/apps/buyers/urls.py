from django.urls import path

from . import views

urlpatterns = [
    path("buyers/me/", views.me, name="buyer-me"),
    path("buyers/recently-viewed/", views.recently_viewed, name="recently-viewed"),
    path("buyers/recently-viewed/<str:public_reference>/", views.recently_viewed_remove, name="recently-viewed-remove"),
    path("buyers/blocked/", views.blocked, name="blocked-users"),
    path("buyers/blocked/<int:user_id>/", views.unblock, name="unblock-user"),
]
