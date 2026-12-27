from django.urls import path

from apps.orders.views import (
    CouponDetailView,
    CouponListCreateView,
    KitchenQueueView,
    OrderCancelView,
    OrderDetailView,
    OrderListCreateView,
    OrderPreviewView,
    OrderStatusUpdateView,
)

urlpatterns = [
    path("orders/preview", OrderPreviewView.as_view(), name="order-preview"),
    path("orders", OrderListCreateView.as_view(), name="orders"),
    path("orders/<int:order_id>", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:order_id>/status", OrderStatusUpdateView.as_view(), name="order-status"),
    path("orders/<int:order_id>/cancel", OrderCancelView.as_view(), name="order-cancel"),
    path("coupons", CouponListCreateView.as_view(), name="coupons"),
    path("coupons/<int:coupon_id>", CouponDetailView.as_view(), name="coupon-detail"),
    path("kitchen/queue", KitchenQueueView.as_view(), name="kitchen-queue"),
]
