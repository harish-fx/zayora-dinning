from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Category, MenuItem, Order, PromoCode, Reservation


class RestaurantFlowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Flatbreads", slug="flatbreads", display_order=1)
        self.dish = MenuItem.objects.create(
            category=self.category,
            name="Margherita Test Pizza",
            description="Classic wood-fired sourdough margherita.",
            price=Decimal("500.00"),
            prep_time_minutes=14,
            is_vegetarian=True,
            is_featured=True,
            is_available=True,
        )
        self.sold_out_dish = MenuItem.objects.create(
            category=self.category,
            name="Seasonal Truffle Special",
            description="Currently unavailable.",
            price=Decimal("850.00"),
            is_available=False,
        )
        self.promo = PromoCode.objects.create(
            code="WELCOME10",
            description="10% off",
            discount_percent=10,
            min_order_amount=Decimal("400.00"),
            is_active=True,
        )
        self.staff = User.objects.create_user(
            username="staff_chef", email="staff@example.com", password="Password@123", is_staff=True
        )
        self.guest = User.objects.create_user(
            username="guest_user", email="guest@example.com", password="Password@123"
        )

    def test_home_and_menu_pages_render(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        res = self.client.get(reverse("menu"), {"q": "Margherita", "dietary": "veg"})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Margherita Test Pizza")

    def test_sold_out_item_cannot_be_added(self):
        res = self.client.post(
            reverse("cart_add", args=[self.sold_out_dish.id]),
            {"quantity": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["ok"])

    def test_cart_promo_and_checkout_creates_order(self):
        add_res = self.client.post(
            reverse("cart_add", args=[self.dish.id]),
            {"quantity": 2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(add_res.status_code, 200)
        self.assertEqual(add_res.json()["cart_count"], 2)

        # Apply promo code on cart page
        self.client.post(reverse("cart"), {"apply_promo": "1", "promo_code": "WELCOME10"})

        # UPI checkout redirects to Razorpay payment page first
        res = self.client.post(
            reverse("checkout"),
            {
                "customer_name": "Arjun Mehta",
                "customer_email": "arjun@example.com",
                "customer_phone": "+91 98000 12345",
                "order_type": "delivery",
                "delivery_address": "12 Palm Avenue, Bengaluru",
                "payment_method": "upi",
                "promo_code_input": "WELCOME10",
                "tip_amount": "50.00",
            },
        )
        order = Order.objects.first()
        self.assertIsNotNone(order)
        self.assertRedirects(res, reverse("order_payment", args=[order.order_number]))
        self.assertEqual(order.payment_status, "pending")

        # Complete payment via simulator verify endpoint -> marks paid & triggers Gmail notifications
        pay_res = self.client.post(
            reverse("order_payment_verify", args=[order.order_number]),
            {"demo_confirm": "1"},
        )
        order.refresh_from_db()
        self.assertRedirects(pay_res, reverse("order_confirmation", args=[order.order_number]))
        self.assertEqual(order.payment_status, "paid")
        self.assertEqual(order.status, "confirmed")
        self.assertTrue(order.razorpay_payment_id.startswith("pay_demo_"))
        self.assertTrue(any("arjun@example.com" in m.to for m in mail.outbox))

        # Subtotal 1000 - 10% discount (100) = 900; 5% tax = 45; delivery free (>=999 subtotal); tip = 50 -> 995.00
        self.assertEqual(order.subtotal, Decimal("1000.00"))
        self.assertEqual(order.discount_amount, Decimal("100.00"))
        self.assertEqual(order.tax_amount, Decimal("45.00"))
        self.assertEqual(order.delivery_fee, Decimal("0.00"))
        self.assertEqual(order.total_amount, Decimal("995.00"))

        # Track API endpoint
        api_res = self.client.get(reverse("api_order_status", args=[order.order_number]))
        self.assertEqual(api_res.status_code, 200)
        self.assertEqual(api_res.json()["status"], "confirmed")

    @override_settings(RAZORPAY_ENABLED=True, RAZORPAY_KEY_ID="rzp_test_key", RAZORPAY_KEY_SECRET="rzp_test_secret")
    def test_razorpay_hmac_signature_verification(self):
        import hashlib
        import hmac

        order = Order.objects.create(
            customer_name="Karthik",
            customer_email="karthik@example.com",
            customer_phone="9840011223",
            order_type="pickup",
            subtotal=Decimal("500.00"),
            total_amount=Decimal("525.00"),
            payment_method="card",
            payment_status="pending",
            status="pending",
            razorpay_order_id="order_test123",
        )
        # Tampered signature must be rejected
        bad = self.client.post(
            reverse("order_payment_verify", args=[order.order_number]),
            {
                "razorpay_order_id": "order_test123",
                "razorpay_payment_id": "pay_test456",
                "razorpay_signature": "bad_sig",
            },
        )
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "pending")
        self.assertRedirects(bad, reverse("order_payment", args=[order.order_number]), fetch_redirect_response=False)

        # Valid HMAC SHA256 signature must succeed
        valid_sig = hmac.new(
            b"rzp_test_secret",
            b"order_test123|pay_test456",
            hashlib.sha256,
        ).hexdigest()
        good = self.client.post(
            reverse("order_payment_verify", args=[order.order_number]),
            {
                "razorpay_order_id": "order_test123",
                "razorpay_payment_id": "pay_test456",
                "razorpay_signature": valid_sig,
            },
        )
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "paid")
        self.assertEqual(order.razorpay_payment_id, "pay_test456")
        self.assertRedirects(good, reverse("order_confirmation", args=[order.order_number]))

    def test_reservation_capacity_validation(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        # Fill 38 out of 40 seats
        Reservation.objects.create(
            guest_name="Big Party",
            guest_email="big@example.com",
            guest_phone="99999",
            date=tomorrow,
            time_slot="20:00",
            party_size=38,
            status="confirmed",
        )
        # Request 4 seats -> should fail validation
        res = self.client.post(
            reverse("reservations"),
            {
                "guest_name": "Late Guest",
                "guest_email": "late@example.com",
                "guest_phone": "88888",
                "date": tomorrow.isoformat(),
                "time_slot": "20:00",
                "party_size": 4,
                "seating_area": "main",
                "occasion": "none",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Only 2 seats remaining")

        # Availability API reports 2 remaining
        avail = self.client.get(reverse("api_slot_availability"), {"date": tomorrow.isoformat()})
        slot_2000 = next(s for s in avail.json()["slots"] if s["value"] == "20:00")
        self.assertEqual(slot_2000["remaining_seats"], 2)

    def test_dashboard_requires_staff_and_updates_order(self):
        order = Order.objects.create(
            customer_name="Meera",
            customer_email="meera@example.com",
            customer_phone="77777",
            order_type="pickup",
            subtotal=Decimal("500.00"),
            total_amount=Decimal("525.00"),
            status="confirmed",
        )
        # Non-staff guest and anonymous users get 404 (kitchen portal stays hidden)
        self.assertEqual(self.client.get(reverse("dashboard:overview")).status_code, 404)
        self.client.force_login(self.guest)
        self.assertEqual(self.client.get(reverse("dashboard:overview")).status_code, 404)
        self.assertNotContains(self.client.get(reverse("home")), "ops-kitchen")
        self.assertNotContains(self.client.get(reverse("home")), "Kitchen Portal")

        # Staff can access dashboard and advance order status
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("dashboard:overview")).status_code, 200)
        self.client.post(reverse("dashboard:order_status", args=[order.id]), {"status": "preparing"})
        order.refresh_from_db()
        self.assertEqual(order.status, "preparing")

    def test_pwa_manifest_service_worker_and_offline_page(self):
        # Manifest returns valid PWA JSON with icons & standalone display
        m_res = self.client.get(reverse("manifest"))
        self.assertEqual(m_res.status_code, 200)
        self.assertIn("application/manifest+json", m_res["Content-Type"])
        data = m_res.json()
        self.assertEqual(data["short_name"], "ZAYORA")
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(len(data["icons"]), 3)

        # Service worker served at root scope without leaking hidden staff prefix
        sw_res = self.client.get(reverse("service_worker"))
        self.assertEqual(sw_res.status_code, 200)
        self.assertEqual(sw_res["Service-Worker-Allowed"], "/")
        self.assertNotIn("ops-kitchen", sw_res.content.decode())

        # Offline fallback renders cleanly
        off_res = self.client.get(reverse("offline"))
        self.assertEqual(off_res.status_code, 200)
        self.assertContains(off_res, "Offline")

        # Home page wires up manifest and theme metadata
        home_res = self.client.get(reverse("home"))
        self.assertContains(home_res, "manifest.webmanifest")
        self.assertContains(home_res, "apple-touch-icon.png")
