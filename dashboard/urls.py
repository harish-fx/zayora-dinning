from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview_view, name="overview"),
    path("orders/", views.orders_view, name="orders"),
    path("orders/<int:order_id>/status/", views.order_update_status_view, name="order_status"),
    path("reservations/", views.reservations_view, name="reservations"),
    path("reservations/<int:reservation_id>/status/", views.reservation_update_status_view, name="reservation_status"),
    path("menu/", views.menu_manage_view, name="menu_manage"),
    path("menu/<int:item_id>/toggle-availability/", views.menu_toggle_availability_view, name="menu_toggle_availability"),
    path("menu/<int:item_id>/toggle-featured/", views.menu_toggle_featured_view, name="menu_toggle_featured"),
]
