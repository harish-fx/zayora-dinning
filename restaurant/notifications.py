import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


def _absolute_url(request, view_name: str, args=None) -> str:
    path = reverse(view_name, args=args or [])
    if request:
        try:
            return request.build_absolute_uri(path)
        except Exception:
            pass
    base = settings.RENDER_EXTERNAL_HOSTNAME
    if base:
        return f"https://{base}{path}"
    return f"http://127.0.0.1:8000{path}"


def _send_html_email(subject: str, template_name: str, context: dict, recipients: list[str]) -> bool:
    clean_recipients = [email.strip() for email in recipients if email and "@" in email]
    if not clean_recipients:
        return False
    context = {**context, "restaurant": settings.RESTAURANT_INFO}
    try:
        html_body = render_to_string(template_name, context)
        text_body = strip_tags(html_body)
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=clean_recipients,
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
        return True
    except Exception as exc:
        logger.warning("Email send failed (%s) to %s: %s", subject, clean_recipients, exc)
        return False


def send_order_confirmation_email(order, request=None) -> bool:
    track_url = f"{_absolute_url(request, 'order_track')}?order_number={order.order_number}"
    context = {
        "order": order,
        "items": order.items.all(),
        "track_url": track_url,
        "heading": "Order Confirmed",
        "subheading": f"Thank you, {order.customer_name}! Our kitchen is preparing your South Indian feast.",
    }
    sent_guest = _send_html_email(
        subject=f"ZAYORA. Order Confirmed — {order.order_number}",
        template_name="emails/order_confirmation.html",
        context=context,
        recipients=[order.customer_email],
    )
    admin_email = settings.RESTAURANT_ADMIN_EMAIL
    if admin_email and admin_email.lower() != order.customer_email.lower():
        _send_html_email(
            subject=f"[New Order] {order.order_number} · ₹{order.total_amount:.2f} — {order.customer_name}",
            template_name="emails/order_confirmation.html",
            context={**context, "heading": "New Kitchen Order Received", "subheading": f"{order.get_order_type_display()} order from {order.customer_name} ({order.customer_phone})."},
            recipients=[admin_email],
        )
    return sent_guest


def send_order_status_email(order, request=None) -> bool:
    track_url = f"{_absolute_url(request, 'order_track')}?order_number={order.order_number}"
    context = {
        "order": order,
        "track_url": track_url,
    }
    return _send_html_email(
        subject=f"ZAYORA. Order {order.order_number} — {order.get_status_display()}",
        template_name="emails/order_status.html",
        context=context,
        recipients=[order.customer_email],
    )


def send_reservation_confirmation_email(reservation, request=None) -> bool:
    context = {
        "reservation": reservation,
        "heading": "Table Reserved",
        "subheading": f"We look forward to hosting you, {reservation.guest_name}!",
    }
    sent_guest = _send_html_email(
        subject=f"ZAYORA. Table Confirmed — {reservation.confirmation_code}",
        template_name="emails/reservation_confirmation.html",
        context=context,
        recipients=[reservation.guest_email],
    )
    admin_email = settings.RESTAURANT_ADMIN_EMAIL
    if admin_email and admin_email.lower() != reservation.guest_email.lower():
        _send_html_email(
            subject=f"[New Reservation] {reservation.confirmation_code} — {reservation.party_size} guests on {reservation.date}",
            template_name="emails/reservation_confirmation.html",
            context={**context, "heading": "New Table Reservation", "subheading": f"{reservation.guest_name} ({reservation.guest_phone})"},
            recipients=[admin_email],
        )
    return sent_guest


def send_contact_alert_email(contact_msg) -> bool:
    admin_email = settings.RESTAURANT_ADMIN_EMAIL
    if not admin_email:
        return False
    try:
        body = (
            f"New guest inquiry on ZAYORA. Fine Dining:\n\n"
            f"Name: {contact_msg.name}\n"
            f"Email: {contact_msg.email}\n"
            f"Phone: {contact_msg.phone or '—'}\n"
            f"Subject: {contact_msg.subject}\n\n"
            f"Message:\n{contact_msg.message}\n"
        )
        msg = EmailMultiAlternatives(
            subject=f"[ZAYORA Inquiry] {contact_msg.subject}",
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[admin_email],
            reply_to=[contact_msg.email],
        )
        msg.send(fail_silently=False)
        return True
    except Exception as exc:
        logger.warning("Contact alert email failed: %s", exc)
        return False
