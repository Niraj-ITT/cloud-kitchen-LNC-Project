from django.urls import path

from apps.kitchen_settings.views import KitchenSettingsView

urlpatterns = [
    path("settings", KitchenSettingsView.as_view(), name="kitchen-settings"),
]
