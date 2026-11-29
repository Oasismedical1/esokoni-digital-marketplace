from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("orders", views.OrderViewSet, basename="order")

urlpatterns = [
    path("orders/settings/<str:ref>/", views.order_settings, name="order-settings"),
    path("orders/reviews/<uuid:public_id>/", views.seller_reviews, name="seller-reviews"),
] + router.urls
