from django.urls import path

from . import views

urlpatterns = [
    path("content/banners/", views.banners, name="content-banners"),
    path("pages/", views.pages, name="content-pages"),
    path("pages/<slug:slug>/", views.page_detail, name="content-page"),
    path("seo/meta/", views.seo_meta, name="seo-meta"),
    path("seo/sitemap.xml", views.sitemap, name="seo-sitemap"),
    path("seo/robots.txt", views.robots, name="seo-robots"),
    path("share/listings/<str:ref>/", views.share_listing, name="share-listing"),
    path("share/businesses/<slug:slug>/", views.share_business, name="share-business"),
    path("admin/content/banners/", views.admin_banners, name="admin-content-banners"),
    path("admin/content/banners/<int:pk>/", views.admin_banner_detail, name="admin-content-banner"),
    path("admin/content/pages/", views.admin_pages, name="admin-content-pages"),
    path("admin/content/pages/<int:pk>/", views.admin_page_detail, name="admin-content-page"),
]
