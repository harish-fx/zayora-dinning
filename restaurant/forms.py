from decimal import Decimal

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import ContactMessage, Order, Reservation, Review, UserProfile


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, required=True)
    last_name = forms.CharField(max_length=60, required=False)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=25, required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        user.email = self.cleaned_data["email"].strip().lower()
        if commit:
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.phone = self.cleaned_data.get("phone", "").strip()
            profile.save()
        return user


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=60, required=False)
    last_name = forms.CharField(max_length=60, required=False)
    email = forms.EmailField(required=True)

    class Meta:
        model = UserProfile
        fields = ("phone", "default_address", "dietary_note")
        widgets = {
            "default_address": forms.Textarea(attrs={"rows": 2, "placeholder": "Street, apartment, landmark, pincode"}),
            "dietary_note": forms.TextInput(attrs={"placeholder": "e.g., Nut allergy, prefer mild spice"}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        self.fields["first_name"].initial = self.user.first_name
        self.fields["last_name"].initial = self.user.last_name
        self.fields["email"].initial = self.user.email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        self.user.first_name = self.cleaned_data.get("first_name", "").strip()
        self.user.last_name = self.cleaned_data.get("last_name", "").strip()
        self.user.email = self.cleaned_data["email"].strip().lower()
        if commit:
            self.user.save()
        return profile


class CheckoutForm(forms.ModelForm):
    tip_amount = forms.DecimalField(
        max_digits=7,
        decimal_places=2,
        required=False,
        min_value=Decimal("0.00"),
        initial=Decimal("0.00"),
    )
    promo_code_input = forms.CharField(max_length=32, required=False, label="Promo code")

    class Meta:
        model = Order
        fields = (
            "customer_name",
            "customer_email",
            "customer_phone",
            "order_type",
            "delivery_address",
            "table_number",
            "payment_method",
            "notes",
        )
        widgets = {
            "delivery_address": forms.Textarea(attrs={"rows": 2, "placeholder": "Full delivery address & landmark"}),
            "table_number": forms.TextInput(attrs={"placeholder": "e.g., T-08"}),
            "notes": forms.Textarea(attrs={"rows": 2, "placeholder": "Allergies, gate code, extra napkins..."}),
        }

    def clean(self):
        cleaned = super().clean()
        order_type = cleaned.get("order_type")
        address = (cleaned.get("delivery_address") or "").strip()
        table_no = (cleaned.get("table_number") or "").strip()
        if order_type == "delivery" and not address:
            self.add_error("delivery_address", "Please provide a delivery address.")
        if order_type == "dine_in" and not table_no:
            self.add_error("table_number", "Please enter your table number for dine-in service.")
        return cleaned


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = (
            "guest_name",
            "guest_email",
            "guest_phone",
            "date",
            "time_slot",
            "party_size",
            "seating_area",
            "occasion",
            "special_requests",
        )
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "party_size": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "special_requests": forms.Textarea(
                attrs={"rows": 2, "placeholder": "High chair, dietary preferences, surprise dessert note..."}
            ),
        }

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date < timezone.localdate():
            raise forms.ValidationError("Please choose today or a future date.")
        return date

    def clean(self):
        cleaned = super().clean()
        date = cleaned.get("date")
        time_slot = cleaned.get("time_slot")
        party_size = cleaned.get("party_size")
        if date and time_slot and party_size:
            remaining = Reservation.remaining_capacity(date, time_slot)
            if party_size > remaining:
                if remaining == 0:
                    self.add_error("time_slot", "This time slot is fully booked. Please select another time.")
                else:
                    self.add_error(
                        "party_size",
                        f"Only {remaining} seat{'s' if remaining != 1 else ''} remaining for that slot.",
                    )
        return cleaned


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("author_name", "rating", "title", "comment")
        widgets = {
            "rating": forms.Select(choices=[(i, f"{i} Star{'s' if i != 1 else ''}") for i in range(5, 0, -1)]),
            "title": forms.TextInput(attrs={"placeholder": "Headline of your experience"}),
            "comment": forms.Textarea(attrs={"rows": 3, "placeholder": "Share what you loved about the food & service..."}),
        }


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ("name", "email", "phone", "subject", "message")
        widgets = {
            "subject": forms.TextInput(attrs={"placeholder": "Private event, catering, feedback..."}),
            "message": forms.Textarea(attrs={"rows": 4, "placeholder": "Tell us how we can help..."}),
        }
