from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import FavouriteViewSet, SavedSearchViewSet, toggle_favourite

router = DefaultRouter()
router.register("favourites", FavouriteViewSet, basename="favourite")
router.register("saved-searches", SavedSearchViewSet, basename="saved-search")
urlpatterns = [
    path("listings/<str:public_reference>/favourite/", toggle_favourite, name="listing-favourite"),
] + router.urls
