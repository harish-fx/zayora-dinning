from datetime import date as dt_date

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import MenuItem, Order, Reservation


@api_view(["GET"])
def api_menu_list(request):
    """Return available menu items with optional category/search filtering."""
    items = MenuItem.objects.select_related("category").filter(is_available=True)
    category = request.GET.get("category")
    query = request.GET.get("q")
    if category:
        items = items.filter(category__slug=category)
    if query:
        items = items.filter(name__icontains=query)

    data = [
        {
            "id": item.id,
            "name": item.name,
            "slug": item.slug,
            "category": item.category.name,
            "price": str(item.price),
            "prep_time_minutes": item.prep_time_minutes,
            "is_vegetarian": item.is_vegetarian,
            "is_vegan": item.is_vegan,
            "is_gluten_free": item.is_gluten_free,
            "spice_level": item.spice_level,
            "is_featured": item.is_featured,
        }
        for item in items
    ]
    return Response({"count": len(data), "results": data})


@api_view(["GET"])
def api_slot_availability(request):
    """Check remaining dining seats for each time slot on a given date."""
    raw_date = request.GET.get("date")
    try:
        target_date = dt_date.fromisoformat(raw_date) if raw_date else None
    except ValueError:
        return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)

    if not target_date:
        return Response({"error": "Query parameter 'date' is required."}, status=400)

    slots = []
    for code, label in Reservation.TIME_SLOT_CHOICES:
        remaining = Reservation.remaining_capacity(target_date, code)
        slots.append({"value": code, "label": label, "remaining_seats": remaining, "available": remaining > 0})
    return Response({"date": target_date.isoformat(), "slots": slots})


@api_view(["GET"])
@permission_classes([IsAuthenticatedOrReadOnly])
def api_order_status(request, order_number):
    order = Order.objects.filter(order_number=order_number.upper()).first()
    if not order:
        return Response({"error": "Order not found."}, status=404)
    return Response(
        {
            "order_number": order.order_number,
            "order_type": order.order_type,
            "status": order.status,
            "status_display": order.get_status_display(),
            "step_index": order.status_step_index,
            "updated_at": order.updated_at.isoformat(),
        }
    )
