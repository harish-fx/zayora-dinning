import secrets
import string
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


def generate_code(prefix: str, length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return f"{prefix}-{''.join(secrets.choice(alphabet) for _ in range(length))}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=25, blank=True)
    default_address = models.TextField(blank=True)
    dietary_note = models.CharField(max_length=160, blank=True)

    def __str__(self):
        return f"Profile for {self.user.username}"


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=220, blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    prep_time_minutes = models.PositiveIntegerField(default=20)
    calories = models.PositiveIntegerField(null=True, blank=True)
    image = models.ImageField(upload_to="menu/", blank=True, null=True)
    image_static = models.CharField(
        max_length=200,
        blank=True,
        help_text="Relative path inside static/ (e.g., images/dish-pizza.jpg)",
    )
    spice_level = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(3)],
        help_text="0 = None, 1 = Mild, 2 = Medium, 3 = Fiery",
    )
    is_vegetarian = models.BooleanField(default=False)
    is_vegan = models.BooleanField(default=False)
    is_gluten_free = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category__display_order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base
            counter = 2
            while MenuItem.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def average_rating(self):
        approved = self.reviews.filter(is_approved=True)
        if not approved.exists():
            return None
        return round(sum(r.rating for r in approved) / approved.count(), 1)

    @property
    def review_count(self):
        return self.reviews.filter(is_approved=True).count()

    def __str__(self):
        return f"{self.name} (₹{self.price})"


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name="cart")
    session_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        return sum((item.line_total for item in self.items.select_related("menu_item")), Decimal("0.00"))

    def __str__(self):
        owner = self.user.username if self.user else f"session:{self.session_key}"
        return f"Cart ({owner})"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(25)])
    special_instructions = models.CharField(max_length=250, blank=True)

    class Meta:
        unique_together = ("cart", "menu_item")

    @property
    def line_total(self):
        return (self.menu_item.price * self.quantity).quantize(Decimal("0.01"))

    def __str__(self):
        return f"{self.quantity}× {self.menu_item.name}"


class PromoCode(models.Model):
    code = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=160, blank=True)
    discount_percent = models.PositiveSmallIntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(90)]
    )
    flat_discount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))]
    )
    min_order_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))]
    )
    is_active = models.BooleanField(default=True)
    valid_until = models.DateField(null=True, blank=True)

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def is_valid_for(self, subtotal: Decimal) -> tuple[bool, str]:
        if not self.is_active:
            return False, "This promo code is no longer active."
        if self.valid_until and self.valid_until < timezone.localdate():
            return False, "This promo code has expired."
        if subtotal < self.min_order_amount:
            return False, f"Minimum order of ₹{self.min_order_amount:.0f} required for {self.code}."
        return True, "Promo code applied."

    def compute_discount(self, subtotal: Decimal) -> Decimal:
        discount = Decimal("0.00")
        if self.discount_percent > 0:
            discount = (subtotal * Decimal(self.discount_percent) / Decimal("100")).quantize(Decimal("0.01"))
        if self.flat_discount > 0:
            discount = max(discount, self.flat_discount)
        return min(discount, subtotal).quantize(Decimal("0.01"))

    def __str__(self):
        return self.code


class Order(models.Model):
    ORDER_TYPE_CHOICES = [
        ("delivery", "Delivery"),
        ("pickup", "Takeaway / Pickup"),
        ("dine_in", "Dine-In Table"),
    ]
    PAYMENT_METHOD_CHOICES = [
        ("upi", "UPI / QR Payment"),
        ("card", "Credit / Debit Card"),
        ("cash", "Cash on Delivery / At Counter"),
    ]
    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("preparing", "Preparing in Kitchen"),
        ("ready", "Ready"),
        ("out_for_delivery", "Out for Delivery"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    STATUS_FLOW = ["pending", "confirmed", "preparing", "ready", "out_for_delivery", "completed"]

    order_number = models.CharField(max_length=24, unique=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    customer_name = models.CharField(max_length=120)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=25)
    order_type = models.CharField(max_length=16, choices=ORDER_TYPE_CHOICES, default="delivery")
    delivery_address = models.TextField(blank=True)
    table_number = models.CharField(max_length=16, blank=True)
    notes = models.TextField(blank=True)
    promo_code = models.ForeignKey(PromoCode, on_delete=models.SET_NULL, null=True, blank=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    tip_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    payment_method = models.CharField(max_length=16, choices=PAYMENT_METHOD_CHOICES, default="upi")
    payment_status = models.CharField(max_length=16, choices=PAYMENT_STATUS_CHOICES, default="pending")
    razorpay_order_id = models.CharField(max_length=64, blank=True)
    razorpay_payment_id = models.CharField(max_length=64, blank=True)
    razorpay_signature = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.order_number:
            candidate = generate_code("SH", 6)
            while Order.objects.filter(order_number=candidate).exists():
                candidate = generate_code("SH", 6)
            self.order_number = candidate
        super().save(*args, **kwargs)

    @property
    def next_status(self):
        if self.status in ("completed", "cancelled"):
            return None
        flow = list(self.STATUS_FLOW)
        if self.order_type != "delivery" and "out_for_delivery" in flow:
            flow.remove("out_for_delivery")
        try:
            idx = flow.index(self.status)
            return flow[idx + 1] if idx + 1 < len(flow) else None
        except ValueError:
            return "confirmed"

    @property
    def status_step_index(self):
        flow = ["pending", "confirmed", "preparing", "ready"]
        if self.order_type == "delivery":
            flow.append("out_for_delivery")
        flow.append("completed")
        if self.status in flow:
            return flow.index(self.status)
        return -1

    @property
    def status_steps(self):
        steps = [
            ("pending", "Placed"),
            ("confirmed", "Confirmed"),
            ("preparing", "Kitchen"),
            ("ready", "Ready"),
        ]
        if self.order_type == "delivery":
            steps.append(("out_for_delivery", "On the Way"))
        steps.append(("completed", "Completed"))
        return steps

    def __str__(self):
        return f"Order {self.order_number} – {self.customer_name} (₹{self.total_amount})"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True, blank=True)
    item_name = models.CharField(max_length=120)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    special_instructions = models.CharField(max_length=250, blank=True)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    def save(self, *args, **kwargs):
        self.line_total = (self.unit_price * self.quantity).quantize(Decimal("0.01"))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity}× {self.item_name}"


class Reservation(models.Model):
    TIME_SLOT_CHOICES = [
        ("12:00", "12:00 PM"),
        ("12:30", "12:30 PM"),
        ("13:00", "1:00 PM"),
        ("13:30", "1:30 PM"),
        ("14:00", "2:00 PM"),
        ("18:30", "6:30 PM"),
        ("19:00", "7:00 PM"),
        ("19:30", "7:30 PM"),
        ("20:00", "8:00 PM"),
        ("20:30", "8:30 PM"),
        ("21:00", "9:00 PM"),
        ("21:30", "9:30 PM"),
    ]
    SEATING_CHOICES = [
        ("main", "Main Dining Room"),
        ("patio", "Garden Patio"),
        ("counter", "Chef's Wood-Fire Counter"),
        ("private", "Private Dining Alcove"),
    ]
    OCCASION_CHOICES = [
        ("none", "Casual Dining"),
        ("birthday", "Birthday"),
        ("anniversary", "Anniversary"),
        ("business", "Business Dinner"),
        ("celebration", "Special Celebration"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("seated", "Seated"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    confirmation_code = models.CharField(max_length=20, unique=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reservations")
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=25)
    date = models.DateField()
    time_slot = models.CharField(max_length=10, choices=TIME_SLOT_CHOICES)
    party_size = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    seating_area = models.CharField(max_length=16, choices=SEATING_CHOICES, default="main")
    occasion = models.CharField(max_length=20, choices=OCCASION_CHOICES, default="none")
    special_requests = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="confirmed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "time_slot"]

    def save(self, *args, **kwargs):
        if not self.confirmation_code:
            candidate = generate_code("RES", 6)
            while Reservation.objects.filter(confirmation_code=candidate).exists():
                candidate = generate_code("RES", 6)
            self.confirmation_code = candidate
        super().save(*args, **kwargs)

    @classmethod
    def remaining_capacity(cls, date, time_slot) -> int:
        booked = (
            cls.objects.filter(date=date, time_slot=time_slot)
            .exclude(status="cancelled")
            .aggregate(total=models.Sum("party_size"))["total"]
            or 0
        )
        max_covers = int(settings.RESTAURANT_INFO.get("max_covers_per_slot", 40))
        return max(0, max_covers - booked)

    def __str__(self):
        return f"{self.confirmation_code} – {self.guest_name} ({self.party_size} guests on {self.date} {self.time_slot})"


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviews")
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.CASCADE, null=True, blank=True, related_name="reviews"
    )
    author_name = models.CharField(max_length=100)
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=120, blank=True)
    comment = models.TextField()
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        target = self.menu_item.name if self.menu_item else "Overall"
        return f"{self.rating}★ by {self.author_name} ({target})"


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=25, blank=True)
    subject = models.CharField(max_length=150)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} – {self.name}"
