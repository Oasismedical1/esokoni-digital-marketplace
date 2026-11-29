from django.urls import path

from . import views

urlpatterns = [
    path("marketplace/home/", views.home, name="marketplace-home"),
    path("marketplace/search/", views.search, name="marketplace-search"),
    path("marketplace/categories/", views.categories, name="marketplace-categories"),
    path("marketplace/categories/<slug:slug>/filters/", views.category_filters, name="marketplace-category-filters"),
]
