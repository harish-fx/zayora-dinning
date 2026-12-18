from django.urls import path

from . import api_views, views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("manifest.webmanifest", views.manifest_view, name="manifest"),
    path("sw.js", views.service_worker_view, name="service_worker"),
    path("offline/", views.offline_view, name="offline"),
    path("about/", views.about_view, name="about"),
    path("menu/", views.menu_view, name="menu"),
    path("menu/<slug:slug>/", views.dish_detail_view, name="dish_detail"),
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:item_id>/", views.cart_add_view, name="cart_add"),
    path("cart/update/<int:item_id>/", views.cart_update_view, name="cart_update"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("order/track/", views.order_track_view, name="order_track"),
    path("order/<str:order_number>/pay/", views.order_payment_view, name="order_payment"),
    path("order/<str:order_number>/pay/verify/", views.order_payment_verify_view, name="order_payment_verify"),
    path("order/<str:order_number>/confirmation/", views.order_confirmation_view, name="order_confirmation"),
    path("reservations/", views.reservations_view, name="reservations"),
    path(
        "reservations/<str:confirmation_code>/confirmation/",
        views.reservation_confirmation_view,
        name="reservation_confirmation",
    ),
    path(
        "reservations/<str:confirmation_code>/cancel/",
        views.reservation_cancel_view,
        name="reservation_cancel",
    ),
    path("reviews/", views.reviews_view, name="reviews"),
    path("contact/", views.contact_view, name="contact"),
    path("account/", views.account_view, name="account"),
    path("auth/register/", views.register_view, name="register"),
    path("auth/login/", views.login_view, name="login"),
    path("auth/logout/", views.logout_view, name="logout"),
    # REST API endpoints
    path("api/menu/", api_views.api_menu_list, name="api_menu"),
    path("api/reservations/availability/", api_views.api_slot_availability, name="api_slot_availability"),
    path("api/orders/<str:order_number>/status/", api_views.api_order_status, name="api_order_status"),
]
