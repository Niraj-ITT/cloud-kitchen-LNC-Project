from django.urls import path

from apps.suppliers.views import PurchaseOrderListCreateView, PurchaseOrderReceiveView

urlpatterns = [
    path("purchase-orders", PurchaseOrderListCreateView.as_view(), name="purchase-orders"),
    path(
        "purchase-orders/<int:po_id>/receive",
        PurchaseOrderReceiveView.as_view(),
        name="purchase-order-receive",
    ),
]
