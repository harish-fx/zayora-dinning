from django.conf import settings

from .models import Cart


def get_cart_for_request(request, create: bool = False):
    if request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart
        return Cart.objects.filter(user=request.user).first()
    session_key = request.session.session_key
    if not session_key:
        if not create:
            return None
        request.session.create()
        session_key = request.session.session_key
    if create:
        cart, _ = Cart.objects.get_or_create(session_key=session_key, user=None)
        return cart
    return Cart.objects.filter(session_key=session_key, user=None).first()


def restaurant_context(request):
    cart = get_cart_for_request(request, create=False)
    count = cart.item_count if cart else 0
    return {
        "restaurant": settings.RESTAURANT_INFO,
        "cart_count": count,
    }
