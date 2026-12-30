from django.urls import path

from apps.delivery.views import (
    AssignDeliveryView,
    CustomerAddressDetailView,
    CustomerAddressListCreateView,
    DeliveryStatusUpdateView,
    DeliveryZoneDetailView,
    DeliveryZoneListCreateView,
    PartnerDeliveriesView,
)

urlpatterns = [
    path("zones", DeliveryZoneListCreateView.as_view(), name="zones"),
    path("zones/<int:zone_id>", DeliveryZoneDetailView.as_view(), name="zone-detail"),
    path("addresses", CustomerAddressListCreateView.as_view(), name="addresses"),
    path("addresses/<int:address_id>", CustomerAddressDetailView.as_view(), name="address-detail"),
    path(
        "orders/<int:order_id>/assign-delivery",
        AssignDeliveryView.as_view(),
        name="assign-delivery",
    ),
    path("deliveries/mine", PartnerDeliveriesView.as_view(), name="deliveries-mine"),
    path(
        "deliveries/<int:delivery_id>/status",
        DeliveryStatusUpdateView.as_view(),
        name="delivery-status",
    ),
]
