from decimal import Decimal

import hashlib
import hmac
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .context_processors import get_cart_for_request
from .forms import (
    CheckoutForm,
    ContactForm,
    ProfileForm,
    RegisterForm,
    ReservationForm,
    ReviewForm,
)
from .models import (
    Cart,
    CartItem,
    Category,
    MenuItem,
    Order,
    OrderItem,
    PromoCode,
    Reservation,
    Review,
    UserProfile,
)
from .notifications import (
    send_contact_alert_email,
    send_order_confirmation_email,
    send_reservation_confirmation_email,
)


def _merge_session_cart_to_user(request, user):
    session_key = request.session.session_key
    if not session_key:
        return
    session_cart = Cart.objects.filter(session_key=session_key, user=None).first()
    if not session_cart:
        return
    user_cart, _ = Cart.objects.get_or_create(user=user)
    for item in session_cart.items.all():
        existing, created = CartItem.objects.get_or_create(
            cart=user_cart,
            menu_item=item.menu_item,
            defaults={"quantity": item.quantity, "special_instructions": item.special_instructions},
        )
        if not created:
            existing.quantity = min(25, existing.quantity + item.quantity)
            if item.special_instructions and not existing.special_instructions:
                existing.special_instructions = item.special_instructions
            existing.save()
    session_cart.delete()


def _calculate_totals(subtotal: Decimal, order_type: str, promo: PromoCode | None, tip: Decimal = Decimal("0.00")):
    tax_rate = Decimal(str(settings.RESTAURANT_INFO.get("tax_rate", "0.05")))
    base_delivery_fee = Decimal(str(settings.RESTAURANT_INFO.get("delivery_fee", "60.00")))
    free_threshold = Decimal(str(settings.RESTAURANT_INFO.get("free_delivery_threshold", "999.00")))

    discount = Decimal("0.00")
    if promo:
        is_valid, _ = promo.is_valid_for(subtotal)
        if is_valid:
            discount = promo.compute_discount(subtotal)

    taxable = max(Decimal("0.00"), subtotal - discount)
    tax = (taxable * tax_rate).quantize(Decimal("0.01"))

    if order_type == "delivery" and subtotal > 0 and subtotal < free_threshold:
        delivery_fee = base_delivery_fee
    else:
        delivery_fee = Decimal("0.00")

    tip = max(Decimal("0.00"), (tip or Decimal("0.00")).quantize(Decimal("0.01")))
    total = (taxable + tax + delivery_fee + tip).quantize(Decimal("0.01"))
    return {
        "subtotal": subtotal.quantize(Decimal("0.01")),
        "discount": discount,
        "tax": tax,
        "delivery_fee": delivery_fee,
        "tip": tip,
        "total": total,
        "free_delivery_threshold": free_threshold,
    }


def offline_view(request):
    return render(request, "restaurant/offline.html")


def manifest_view(request):
    manifest = {
        "name": f"{settings.RESTAURANT_INFO['name']} {settings.RESTAURANT_INFO['subtitle']}",
        "short_name": settings.RESTAURANT_INFO["display_name"],
        "description": f"{settings.RESTAURANT_INFO['tagline']} — {settings.RESTAURANT_INFO['credit']}",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#071510",
        "theme_color": "#071510",
        "categories": ["food", "lifestyle"],
        "icons": [
            {
                "src": static("images/icons/icon-192.png"),
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("images/icons/icon-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("images/icons/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [
            {
                "name": "South Indian Menu",
                "short_name": "Menu",
                "url": "/menu/",
                "icons": [{"src": static("images/icons/icon-192.png"), "sizes": "192x192"}],
            },
            {
                "name": "Reserve a Table",
                "short_name": "Reserve",
                "url": "/reservations/",
                "icons": [{"src": static("images/icons/icon-192.png"), "sizes": "192x192"}],
            },
            {
                "name": "Track Order",
                "short_name": "Track",
                "url": "/order/track/",
                "icons": [{"src": static("images/icons/icon-192.png"), "sizes": "192x192"}],
            },
        ],
    }
    return JsonResponse(manifest, content_type="application/manifest+json")


def service_worker_view(request):
    sw_path = settings.BASE_DIR / "static" / "sw.js"
    content = sw_path.read_text(encoding="utf-8")
    response = HttpResponse(content, content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def about_view(request):
    rating_stats = Review.objects.filter(is_approved=True).aggregate(avg=Avg("rating"), count=Count("id"))
    return render(
        request,
        "restaurant/about.html",
        {
            "avg_rating": round(rating_stats["avg"], 1) if rating_stats["avg"] else 4.9,
            "review_count": rating_stats["count"] or 0,
            "dish_count": MenuItem.objects.filter(is_available=True).count(),
        },
    )


def home_view(request):
    featured_items = (
        MenuItem.objects.filter(is_available=True, is_featured=True)
        .select_related("category")[:3]
    )
    categories = Category.objects.annotate(item_count=Count("items", filter=Q(items__is_available=True)))
    reviews = Review.objects.filter(is_approved=True, menu_item__isnull=True)[:3]
    rating_stats = Review.objects.filter(is_approved=True).aggregate(avg=Avg("rating"), count=Count("id"))
    return render(
        request,
        "restaurant/home.html",
        {
            "featured_items": featured_items,
            "categories": categories,
            "reviews": reviews,
            "avg_rating": round(rating_stats["avg"], 1) if rating_stats["avg"] else 4.9,
            "review_count": rating_stats["count"] or 0,
        },
    )


def menu_view(request):
    categories = Category.objects.all()
    items = MenuItem.objects.select_related("category").all()

    selected_category = request.GET.get("category", "").strip()
    search_query = request.GET.get("q", "").strip()
    dietary = request.GET.get("dietary", "").strip()
    sort_by = request.GET.get("sort", "category").strip()

    if selected_category:
        items = items.filter(category__slug=selected_category)
    if search_query:
        items = items.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(category__name__icontains=search_query)
        )
    if dietary == "veg":
        items = items.filter(is_vegetarian=True)
    elif dietary == "vegan":
        items = items.filter(is_vegan=True)
    elif dietary == "gf":
        items = items.filter(is_gluten_free=True)
    elif dietary == "spicy":
        items = items.filter(spice_level__gte=2)
    elif dietary == "featured":
        items = items.filter(is_featured=True)

    if sort_by == "price_asc":
        items = items.order_by("price", "name")
    elif sort_by == "price_desc":
        items = items.order_by("-price", "name")
    elif sort_by == "prep":
        items = items.order_by("prep_time_minutes", "name")
    else:
        items = items.order_by("category__display_order", "-is_featured", "name")

    return render(
        request,
        "restaurant/menu.html",
        {
            "categories": categories,
            "items": items,
            "selected_category": selected_category,
            "search_query": search_query,
            "dietary": dietary,
            "sort_by": sort_by,
        },
    )


def dish_detail_view(request, slug):
    dish = get_object_or_404(MenuItem.objects.select_related("category"), slug=slug)
    related_dishes = (
        MenuItem.objects.filter(category=dish.category, is_available=True)
        .exclude(pk=dish.pk)[:3]
    )
    reviews = dish.reviews.filter(is_approved=True)

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.menu_item = dish
            if request.user.is_authenticated:
                review.user = request.user
            review.save()
            messages.success(request, "Thank you! Your review has been posted.")
            return redirect("dish_detail", slug=dish.slug)
    else:
        initial = {}
        if request.user.is_authenticated:
            initial["author_name"] = request.user.get_full_name() or request.user.username
        form = ReviewForm(initial=initial)

    return render(
        request,
        "restaurant/dish_detail.html",
        {
            "dish": dish,
            "related_dishes": related_dishes,
            "reviews": reviews,
            "review_form": form,
        },
    )


@require_POST
def cart_add_view(request, item_id):
    menu_item = get_object_or_404(MenuItem, pk=item_id)
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or "application/json" in request.headers.get("Accept", "")

    if not menu_item.is_available:
        msg = f"Sorry, {menu_item.name} is currently sold out."
        if is_ajax:
            return JsonResponse({"ok": False, "message": msg}, status=400)
        messages.warning(request, msg)
        return redirect(request.META.get("HTTP_REFERER", "menu"))

    try:
        qty = int(request.POST.get("quantity", 1))
    except (ValueError, TypeError):
        qty = 1
    qty = max(1, min(25, qty))
    instructions = request.POST.get("special_instructions", "").strip()[:250]

    cart = get_cart_for_request(request, create=True)
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        menu_item=menu_item,
        defaults={"quantity": qty, "special_instructions": instructions},
    )
    if not created:
        cart_item.quantity = min(25, cart_item.quantity + qty)
        if instructions:
            cart_item.special_instructions = instructions
        cart_item.save()

    msg = f"Added {qty}× {menu_item.name} to your bag."
    if is_ajax:
        return JsonResponse(
            {
                "ok": True,
                "message": msg,
                "cart_count": cart.item_count,
                "subtotal": str(cart.subtotal),
            }
        )
    messages.success(request, msg)
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or reverse("menu")
    return redirect(next_url)


@require_POST
def cart_update_view(request, item_id):
    cart = get_cart_for_request(request, create=False)
    if not cart:
        return redirect("cart")
    cart_item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    action = request.POST.get("action", "set")

    if action == "inc":
        cart_item.quantity = min(25, cart_item.quantity + 1)
        cart_item.save()
    elif action == "dec":
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save()
        else:
            cart_item.delete()
    elif action == "remove":
        cart_item.delete()
        messages.info(request, "Item removed from your bag.")
    else:
        try:
            qty = int(request.POST.get("quantity", cart_item.quantity))
        except (ValueError, TypeError):
            qty = cart_item.quantity
        if qty <= 0:
            cart_item.delete()
        else:
            cart_item.quantity = min(25, qty)
            cart_item.save()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        totals = _calculate_totals(cart.subtotal, "delivery", None)
        return JsonResponse(
            {
                "ok": True,
                "cart_count": cart.item_count,
                "subtotal": str(totals["subtotal"]),
                "tax": str(totals["tax"]),
                "delivery_fee": str(totals["delivery_fee"]),
                "total": str(totals["total"]),
            }
        )
    return redirect("cart")


def cart_view(request):
    cart = get_cart_for_request(request, create=False)
    items = cart.items.select_related("menu_item", "menu_item__category").all() if cart else []
    subtotal = cart.subtotal if cart else Decimal("0.00")

    promo_obj = None
    promo_code_str = request.session.get("applied_promo_code", "")
    if promo_code_str:
        candidate = PromoCode.objects.filter(code__iexact=promo_code_str).first()
        if candidate and candidate.is_valid_for(subtotal)[0]:
            promo_obj = candidate
        else:
            request.session.pop("applied_promo_code", None)

    if request.method == "POST" and "apply_promo" in request.POST:
        code = request.POST.get("promo_code", "").strip().upper()
        if not code:
            request.session.pop("applied_promo_code", None)
            messages.info(request, "Promo code cleared.")
        else:
            candidate = PromoCode.objects.filter(code__iexact=code).first()
            if not candidate:
                messages.error(request, f"Promo code '{code}' was not found.")
            else:
                ok, reason = candidate.is_valid_for(subtotal)
                if ok:
                    request.session["applied_promo_code"] = candidate.code
                    messages.success(request, f"Applied {candidate.code}! {candidate.description}")
                else:
                    messages.warning(request, reason)
        return redirect("cart")

    totals = _calculate_totals(subtotal, "delivery", promo_obj)
    remaining_for_free_delivery = max(Decimal("0.00"), totals["free_delivery_threshold"] - subtotal)

    return render(
        request,
        "restaurant/cart.html",
        {
            "cart": cart,
            "items": items,
            "promo": promo_obj,
            "totals": totals,
            "remaining_for_free_delivery": remaining_for_free_delivery,
        },
    )


def checkout_view(request):
    cart = get_cart_for_request(request, create=False)
    if not cart or not cart.items.exists():
        messages.info(request, "Your bag is empty — explore our menu to get started.")
        return redirect("menu")

    items = cart.items.select_related("menu_item").all()
    subtotal = cart.subtotal
    session_promo = request.session.get("applied_promo_code", "")
    promo_obj = PromoCode.objects.filter(code__iexact=session_promo).first() if session_promo else None
    if promo_obj and not promo_obj.is_valid_for(subtotal)[0]:
        promo_obj = None

    initial = {"order_type": "delivery", "payment_method": "upi", "promo_code_input": session_promo}
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        initial.update(
            {
                "customer_name": request.user.get_full_name() or request.user.username,
                "customer_email": request.user.email,
                "customer_phone": profile.phone,
                "delivery_address": profile.default_address,
            }
        )

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            # Verify promo code from form input if changed
            promo_input = (form.cleaned_data.get("promo_code_input") or "").strip().upper()
            active_promo = None
            if promo_input:
                candidate = PromoCode.objects.filter(code__iexact=promo_input).first()
                if candidate and candidate.is_valid_for(subtotal)[0]:
                    active_promo = candidate
                else:
                    messages.warning(request, f"Promo code '{promo_input}' could not be applied.")

            tip = form.cleaned_data.get("tip_amount") or Decimal("0.00")
            totals = _calculate_totals(subtotal, form.cleaned_data["order_type"], active_promo, tip)

            with transaction.atomic():
                order = form.save(commit=False)
                if request.user.is_authenticated:
                    order.user = request.user
                order.promo_code = active_promo
                order.subtotal = totals["subtotal"]
                order.discount_amount = totals["discount"]
                order.tax_amount = totals["tax"]
                order.delivery_fee = totals["delivery_fee"]
                order.tip_amount = totals["tip"]
                order.total_amount = totals["total"]
                order.payment_status = "pending"
                order.status = "pending" if order.payment_method in ("upi", "card") else "confirmed"
                order.save()

                for ci in items:
                    OrderItem.objects.create(
                        order=order,
                        menu_item=ci.menu_item,
                        item_name=ci.menu_item.name,
                        unit_price=ci.menu_item.price,
                        quantity=ci.quantity,
                        special_instructions=ci.special_instructions,
                        line_total=ci.line_total,
                    )

                cart.items.all().delete()
                request.session.pop("applied_promo_code", None)

            # Save recent order numbers in session for guest tracking
            recent = request.session.get("recent_orders", [])
            recent.insert(0, order.order_number)
            request.session["recent_orders"] = recent[:10]

            if order.payment_method in ("upi", "card"):
                return redirect("order_payment", order_number=order.order_number)

            send_order_confirmation_email(order, request=request)
            messages.success(request, f"Order {order.order_number} placed! A confirmation email has been sent.")
            return redirect("order_confirmation", order_number=order.order_number)
    else:
        form = CheckoutForm(initial=initial)

    totals = _calculate_totals(subtotal, "delivery", promo_obj)
    return render(
        request,
        "restaurant/checkout.html",
        {
            "form": form,
            "items": items,
            "promo": promo_obj,
            "totals": totals,
        },
    )


def order_payment_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    if order.payment_status == "paid":
        return redirect("order_confirmation", order_number=order.order_number)

    amount_paise = int((order.total_amount * Decimal("100")).to_integral_value())
    razorpay_enabled = settings.RAZORPAY_ENABLED
    razorpay_key_id = settings.RAZORPAY_KEY_ID
    razorpay_error = None

    if razorpay_enabled and not order.razorpay_order_id:
        try:
            import razorpay

            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            rp_order = client.order.create(
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": order.order_number,
                    "payment_capture": 1,
                }
            )
            order.razorpay_order_id = rp_order["id"]
            order.save(update_fields=["razorpay_order_id"])
        except Exception as exc:
            razorpay_error = f"Could not initialize Razorpay checkout: {exc}"
            razorpay_enabled = False
    elif not razorpay_enabled and not order.razorpay_order_id:
        order.razorpay_order_id = f"demo_order_{order.order_number.replace('-', '').lower()}"
        order.save(update_fields=["razorpay_order_id"])

    return render(
        request,
        "restaurant/payment.html",
        {
            "order": order,
            "amount_paise": amount_paise,
            "razorpay_enabled": razorpay_enabled,
            "razorpay_key_id": razorpay_key_id,
            "razorpay_error": razorpay_error,
        },
    )


@require_POST
def order_payment_verify_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    if order.payment_status == "paid":
        return redirect("order_confirmation", order_number=order.order_number)

    demo_confirm = request.POST.get("demo_confirm") == "1"

    if demo_confirm and not settings.RAZORPAY_ENABLED:
        order.razorpay_payment_id = f"pay_demo_{secrets.token_hex(5).upper()}"
        order.payment_status = "paid"
        order.status = "confirmed"
        order.save(update_fields=["razorpay_payment_id", "payment_status", "status", "updated_at"])
        send_order_confirmation_email(order, request=request)
        messages.success(request, f"Demo payment verified! Receipt sent to {order.customer_email}.")
        return redirect("order_confirmation", order_number=order.order_number)

    rp_order_id = request.POST.get("razorpay_order_id", "").strip()
    rp_payment_id = request.POST.get("razorpay_payment_id", "").strip()
    rp_signature = request.POST.get("razorpay_signature", "").strip()

    if not settings.RAZORPAY_ENABLED or not (rp_order_id and rp_payment_id and rp_signature):
        messages.error(request, "Payment verification failed — missing payment credentials.")
        return redirect("order_payment", order_number=order.order_number)

    payload = f"{rp_order_id}|{rp_payment_id}".encode("utf-8")
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, rp_signature):
        messages.error(request, "Payment signature could not be verified. Please contact support.")
        return redirect("order_payment", order_number=order.order_number)

    order.razorpay_order_id = rp_order_id
    order.razorpay_payment_id = rp_payment_id
    order.razorpay_signature = rp_signature
    order.payment_status = "paid"
    order.status = "confirmed"
    order.save(update_fields=["razorpay_order_id", "razorpay_payment_id", "razorpay_signature", "payment_status", "status", "updated_at"])
    send_order_confirmation_email(order, request=request)
    messages.success(request, f"Payment successful! Confirmation email sent to {order.customer_email}.")
    return redirect("order_confirmation", order_number=order.order_number)


def order_confirmation_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    return render(request, "restaurant/order_confirmation.html", {"order": order})


def order_track_view(request):
    code = request.GET.get("order_number", "").strip().upper()
    order = None
    not_found = False
    if code:
        order = Order.objects.prefetch_related("items").filter(order_number=code).first()
        if not order:
            not_found = True

    recent_codes = request.session.get("recent_orders", [])
    recent_orders = Order.objects.filter(order_number__in=recent_codes)[:5] if recent_codes else []
    if request.user.is_authenticated and not recent_orders:
        recent_orders = Order.objects.filter(user=request.user)[:5]

    return render(
        request,
        "restaurant/order_track.html",
        {
            "order": order,
            "searched_code": code,
            "not_found": not_found,
            "recent_orders": recent_orders,
        },
    )


def reservations_view(request):
    if request.method == "POST":
        form = ReservationForm(request.POST)
        if form.is_valid():
            reservation = form.save(commit=False)
            if request.user.is_authenticated:
                reservation.user = request.user
            reservation.status = "confirmed"
            reservation.save()
            send_reservation_confirmation_email(reservation, request=request)
            messages.success(
                request,
                f"Table reserved! Confirmation {reservation.confirmation_code} emailed to {reservation.guest_email}.",
            )
            return redirect("reservation_confirmation", confirmation_code=reservation.confirmation_code)
    else:
        default_date = timezone.localdate()
        initial = {"date": default_date, "party_size": 2, "time_slot": "19:30"}
        if request.user.is_authenticated:
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            initial.update(
                {
                    "guest_name": request.user.get_full_name() or request.user.username,
                    "guest_email": request.user.email,
                    "guest_phone": profile.phone,
                }
            )
        form = ReservationForm(initial=initial)

    return render(request, "restaurant/reservations.html", {"form": form})


def reservation_confirmation_view(request, confirmation_code):
    reservation = get_object_or_404(Reservation, confirmation_code=confirmation_code)
    return render(request, "restaurant/reservation_confirmation.html", {"reservation": reservation})


@login_required
@require_POST
def reservation_cancel_view(request, confirmation_code):
    reservation = get_object_or_404(Reservation, confirmation_code=confirmation_code)
    if reservation.user != request.user and not request.user.is_staff:
        messages.error(request, "You do not have permission to cancel this reservation.")
        return redirect("account")
    if reservation.status in ("completed", "cancelled"):
        messages.info(request, "This reservation can no longer be cancelled.")
    else:
        reservation.status = "cancelled"
        reservation.save()
        messages.success(request, f"Reservation {reservation.confirmation_code} has been cancelled.")
    return redirect("account")


def reviews_view(request):
    reviews = Review.objects.filter(is_approved=True).select_related("menu_item")
    stats = reviews.aggregate(avg=Avg("rating"), count=Count("id"))

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            if request.user.is_authenticated:
                review.user = request.user
            dish_id = request.POST.get("menu_item")
            if dish_id and dish_id.isdigit():
                review.menu_item = MenuItem.objects.filter(pk=int(dish_id)).first()
            review.save()
            messages.success(request, "Thank you for sharing your dining experience!")
            return redirect("reviews")
    else:
        initial = {}
        if request.user.is_authenticated:
            initial["author_name"] = request.user.get_full_name() or request.user.username
        form = ReviewForm(initial=initial)

    dishes = MenuItem.objects.filter(is_available=True).order_by("name")
    return render(
        request,
        "restaurant/reviews.html",
        {
            "reviews": reviews,
            "avg_rating": round(stats["avg"], 1) if stats["avg"] else 0,
            "review_count": stats["count"] or 0,
            "form": form,
            "dishes": dishes,
        },
    )


def contact_view(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_msg = form.save()
            send_contact_alert_email(contact_msg)
            messages.success(request, "Message received! Our hospitality team will reply shortly.")
            return redirect("contact")
    else:
        initial = {}
        if request.user.is_authenticated:
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            initial = {
                "name": request.user.get_full_name() or request.user.username,
                "email": request.user.email,
                "phone": profile.phone,
            }
        form = ContactForm(initial=initial)
    return render(request, "restaurant/contact.html", {"form": form})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("account")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            old_session_key = request.session.session_key
            user = form.save()
            # Keep session cart items before login cycles the session
            session_cart = (
                Cart.objects.filter(session_key=old_session_key, user=None).first()
                if old_session_key
                else None
            )
            login(request, user)
            if session_cart:
                user_cart, _ = Cart.objects.get_or_create(user=user)
                for item in session_cart.items.all():
                    CartItem.objects.get_or_create(
                        cart=user_cart,
                        menu_item=item.menu_item,
                        defaults={"quantity": item.quantity, "special_instructions": item.special_instructions},
                    )
                session_cart.delete()
            messages.success(request, f"Welcome to ZAYORA, {user.first_name or user.username}!")
            return redirect("account")
    else:
        form = RegisterForm()
    return render(request, "restaurant/auth/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("account")
    if request.method == "POST":
        old_session_key = request.session.session_key
        session_cart = (
            Cart.objects.filter(session_key=old_session_key, user=None).first()
            if old_session_key
            else None
        )
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if session_cart:
                user_cart, _ = Cart.objects.get_or_create(user=user)
                for item in session_cart.items.all():
                    existing, created = CartItem.objects.get_or_create(
                        cart=user_cart,
                        menu_item=item.menu_item,
                        defaults={"quantity": item.quantity, "special_instructions": item.special_instructions},
                    )
                    if not created:
                        existing.quantity = min(25, existing.quantity + item.quantity)
                        existing.save()
                session_cart.delete()
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            next_url = request.GET.get("next") or request.POST.get("next") or "account"
            return redirect(next_url)
    else:
        form = AuthenticationForm()
    return render(request, "restaurant/auth/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("home")


@login_required
def account_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated.")
            return redirect("account")
    else:
        form = ProfileForm(instance=profile, user=request.user)

    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    reservations = Reservation.objects.filter(user=request.user).order_by("-date", "-time_slot")
    return render(
        request,
        "restaurant/account.html",
        {
            "form": form,
            "orders": orders,
            "reservations": reservations,
        },
    )
