from django.urls import path

from .order_views import (
    OrderDetailView, OrderListCreateView, OrderPackView, OrderRecostView, OrderRefrigerateView, OrderReleaseView,
    OrderStartView, OrderWarehousesView)

urlpatterns = [
    path('', OrderListCreateView.as_view(), name='production-order-list'),
    path('warehouses/', OrderWarehousesView.as_view(), name='production-order-warehouses'),
    path('<uuid:order_id>/', OrderDetailView.as_view(), name='production-order-detail'),
    path('<uuid:order_id>/start/', OrderStartView.as_view(), name='production-order-start'),
    path('<uuid:order_id>/refrigerate/', OrderRefrigerateView.as_view(), name='production-order-refrigerate'),
    path('<uuid:order_id>/pack/', OrderPackView.as_view(), name='production-order-pack'),
    path('<uuid:order_id>/recost/', OrderRecostView.as_view(), name='production-order-recost'),
    path('<uuid:order_id>/release/', OrderReleaseView.as_view(), name='production-order-release'),
]
