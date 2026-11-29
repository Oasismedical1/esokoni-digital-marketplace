from django.urls import path

from . import views

urlpatterns = [
    path("locations/countries/", views.countries, name="countries"),
    path("locations/districts/", views.districts, name="districts"),
    path("locations/districts/<int:pk>/towns/", views.district_towns, name="district-towns"),
    path("locations/towns/<int:pk>/localities/", views.town_localities, name="town-localities"),
]
