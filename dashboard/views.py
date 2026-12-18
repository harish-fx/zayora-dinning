from decimal import Decimal

from functools import wraps

from django.contrib import messages
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from restaurant.models import Category, ContactMessage, MenuItem, Order, Reservation
from restaurant.notifications import send_order_status_email


def hidden_staff_required(view_func):
    """Hide the kitchen portal completely: return 404 to non-staff and anonymous visitors."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_staff):
            raise Http404()
        return view_func(request, *args, **kwargs)

    return _wrapped


@hidden_staff_required
def overview_view(request):
    today = timezone.localdate()
    all_orders = Order.objects.all()
    active_orders = all_orders.exclude(status__in=("completed", "cancelled")).order_by("-created_at")
    revenue_today = (
        all_orders.filter(created_at__date=today)
        .exclude(status="cancelled")
        .aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )
    total_revenue = (
        all_orders.exclude(status="cancelled").aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )
    today_reservations = (
        Reservation.objects.filter(date=today).exclude(status="cancelled").order_by("time_slot")
    )
    unresolved_messages = ContactMessage.objects.filter(is_resolved=False)[:5]
    sold_out_count = MenuItem.objects.filter(is_available=False).count()

    return render(
        request,
        "dashboard/overview.html",
        {
            "active_orders": active_orders[:8],
            "active_order_count": active_orders.count(),
            "orders_today_count": all_orders.filter(created_at__date=today).count(),
            "revenue_today": revenue_today,
            "total_revenue": total_revenue,
            "today_reservations": today_reservations,
            "today_covers": sum(r.party_size for r in today_reservations),
            "sold_out_count": sold_out_count,
            "unresolved_messages": unresolved_messages,
        },
    )


@hidden_staff_required
def orders_view(request):
    status_filter = request.GET.get("status", "active").strip()
    orders = Order.objects.prefetch_related("items")

    if status_filter == "active":
        orders = orders.exclude(status__in=("completed", "cancelled"))
    elif status_filter in dict(Order.STATUS_CHOICES):
        orders = orders.filter(status=status_filter)

    return render(
        request,
        "dashboard/orders.html",
        {
            "orders": orders.order_by("-created_at"),
            "status_filter": status_filter,
            "status_choices": Order.STATUS_CHOICES,
        },
    )


@hidden_staff_required
@require_POST
def order_update_status_view(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    new_status = request.POST.get("status", "").strip()
    valid_statuses = dict(Order.STATUS_CHOICES)
    if new_status in valid_statuses:
        order.status = new_status
        if new_status == "completed":
            order.payment_status = "paid"
        order.save()
        send_order_status_email(order, request=request)
        messages.success(request, f"Order {order.order_number} moved to {valid_statuses[new_status]} (email notification sent).")
    return redirect(request.META.get("HTTP_REFERER", "dashboard:orders"))


@hidden_staff_required
def reservations_view(request):
    scope = request.GET.get("scope", "upcoming").strip()
    today = timezone.localdate()
    reservations = Reservation.objects.all()
    if scope == "today":
        reservations = reservations.filter(date=today)
    elif scope == "upcoming":
        reservations = reservations.filter(date__gte=today).exclude(status="cancelled")
    elif scope == "cancelled":
        reservations = reservations.filter(status="cancelled")
    return render(
        request,
        "dashboard/reservations.html",
        {
            "reservations": reservations.order_by("date", "time_slot"),
            "scope": scope,
            "status_choices": Reservation.STATUS_CHOICES,
        },
    )


@hidden_staff_required
@require_POST
def reservation_update_status_view(request, reservation_id):
    reservation = get_object_or_404(Reservation, pk=reservation_id)
    new_status = request.POST.get("status", "").strip()
    valid_statuses = dict(Reservation.STATUS_CHOICES)
    if new_status in valid_statuses:
        reservation.status = new_status
        reservation.save()
        messages.success(
            request,
            f"Reservation {reservation.confirmation_code} marked {valid_statuses[new_status]}.",
        )
    return redirect(request.META.get("HTTP_REFERER", "dashboard:reservations"))


@hidden_staff_required
def menu_manage_view(request):
    categories = Category.objects.prefetch_related("items").all()
    return render(request, "dashboard/menu_manage.html", {"categories": categories})


@hidden_staff_required
@require_POST
def menu_toggle_availability_view(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    item.is_available = not item.is_available
    item.save()
    state = "available" if item.is_available else "sold out"
    messages.info(request, f"{item.name} is now marked {state}.")
    return redirect("dashboard:menu_manage")


@hidden_staff_required
@require_POST
def menu_toggle_featured_view(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    item.is_featured = not item.is_featured
    item.save()
    state = "featured on Home" if item.is_featured else "removed from featured"
    messages.info(request, f"{item.name} {state}.")
    return redirect("dashboard:menu_manage")
