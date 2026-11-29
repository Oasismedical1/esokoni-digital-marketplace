from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

api_v1 = [
    path("", include("apps.administration.urls")),  # /admin/... staff API, appeals, verification, support
    path("", include("apps.core.urls")),
    path("auth/", include("apps.accounts.urls")),
    path("businesses/", include("apps.businesses.urls")),
    path("", include("apps.categories.urls")),
    path("", include("apps.locations.urls")),
    # inquiries + favourites first: they add listings/<ref>/inquire/ and /favourite/
    path("", include("apps.inquiries.urls")),
    path("", include("apps.favourites.urls")),
    path("", include("apps.listings.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.sellers.urls")),
    path("", include("apps.buyers.urls")),
    path("", include("apps.messaging.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.billing.urls")),
    path("", include("apps.communications.urls")),  # Stage 8: notification centre, preferences, auth codes
    path("", include("apps.security.urls")),  # Stage 8B: staff two-factor sign-in
    path("", include("apps.content.urls")),  # Stage 8B: banners, pages, SEO, share previews
    path("", include("apps.insights.urls")),  # Stage 8C: advert statistics, advertising sales, KPIs
    path("", include("apps.orders.urls")),  # Stage 8D: online orders, order cards in Messages, seller ratings
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    # Old address kept so nothing already using it breaks; use /api/v1/businesses/ from now on.
    path("api/businesses/", include("apps.businesses.urls")),
]

# API documentation: /api/docs/ (Swagger) and /api/schema/ (OpenAPI file), when drf-spectacular is installed
if "drf_spectacular" in settings.INSTALLED_APPS:
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    ]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
