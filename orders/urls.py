from django.urls import path

from . import delivery_views, order_views, store_views

urlpatterns = [
    # Stores
    path("stores/", store_views.store_list, name="store_list"),
    path("stores/new/", store_views.store_create, name="store_create"),
    path("stores/<int:pk>/edit/", store_views.store_edit, name="store_edit"),
    path("stores/<int:pk>/delete/", store_views.store_delete, name="store_delete"),
    # Orders (customer & shared detail)
    path("orders/", order_views.order_list, name="order_list"),
    path("orders/new/", order_views.order_create, name="order_create"),
    path("orders/<int:pk>/", order_views.order_detail, name="order_detail"),
    path("orders/<int:pk>/edit/", order_views.order_edit, name="order_edit"),
    path("orders/<int:pk>/delete/", order_views.order_delete, name="order_delete"),
    # Deliveries (rider)
    path("deliveries/", delivery_views.delivery_list, name="delivery_list"),
    path("deliveries/<int:pk>/accept/", delivery_views.delivery_accept, name="delivery_accept"),
    path(
        "deliveries/<int:pk>/advance/",
        delivery_views.delivery_advance_status,
        name="delivery_advance_status",
    ),
    # Admin orders overview
    path("manage/orders/", delivery_views.admin_order_list, name="admin_order_list"),
]
