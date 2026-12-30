from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.common.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.audit.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/", include("apps.kitchen_settings.urls")),
    path("api/", include("apps.menu.urls")),
    path("api/", include("apps.delivery.urls")),
    path("api/", include("apps.orders.urls")),
    path("api/", include("apps.inventory.urls")),
    path("api/", include("apps.payments.urls")),
    path("api/", include("apps.suppliers.urls")),
    path("api/", include("apps.reports.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
