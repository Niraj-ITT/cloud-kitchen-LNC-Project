from django.urls import path

from apps.delivery.views import (
    CustomerAddressDetailView,
    CustomerAddressListCreateView,
    DeliveryZoneDetailView,
    DeliveryZoneListCreateView,
)

urlpatterns = [
    path("zones", DeliveryZoneListCreateView.as_view(), name="zones"),
    path("zones/<int:zone_id>", DeliveryZoneDetailView.as_view(), name="zone-detail"),
    path("addresses", CustomerAddressListCreateView.as_view(), name="addresses"),
    path("addresses/<int:address_id>", CustomerAddressDetailView.as_view(), name="address-detail"),
]
