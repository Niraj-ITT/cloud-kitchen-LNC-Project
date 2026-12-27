from django.urls import path

from apps.notifications.views import NotificationListView

urlpatterns = [
    path("notifications", NotificationListView.as_view(), name="notifications"),
]
