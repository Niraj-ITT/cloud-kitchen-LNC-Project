from django.urls import path

from apps.orders.views import OrderPreviewView

urlpatterns = [
    path("orders/preview", OrderPreviewView.as_view(), name="order-preview"),
]
