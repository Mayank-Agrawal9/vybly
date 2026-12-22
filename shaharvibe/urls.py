from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/auth/", include("apps.authentication.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.cities.urls")),
    path("api/v1/", include("apps.moderation.urls")),
    path("api/v1/", include("apps.reports.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.profiles.urls")),
    path("api/v1/", include("apps.places.urls")),
    path("api/v1/", include("apps.businesses.urls")),
    path("api/v1/", include("apps.creators.urls")),
    path("api/v1/", include("apps.discovery.urls")),
    path("api/v1/", include("apps.search.urls")),
    path("api/v1/", include("apps.social.urls")),
    path("api/v1/", include("apps.saved_items.urls")),
    path("api/v1/", include("apps.community.urls")),
    path("api/v1/", include("apps.polls.urls")),
    path("api/v1/", include("apps.collaborations.urls")),
    path("api/v1/", include("apps.events.urls")),
    path("api/v1/", include("apps.plans.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.messaging.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    if "silk" in settings.INSTALLED_APPS:
        urlpatterns += [path("silk/", include("silk.urls", namespace="silk"))]
