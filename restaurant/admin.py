from django.contrib import admin

from .models import (
    Cart,
    CartItem,
    Category,
    ContactMessage,
    MenuItem,
    Order,
    OrderItem,
    PromoCode,
    Reservation,
    Review,
    UserProfile,
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "dietary_note")
    search_fields = ("user__username", "user__email", "phone")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_featured", "is_available", "is_vegetarian", "prep_time_minutes")
    list_filter = ("category", "is_available", "is_featured", "is_vegetarian", "is_vegan", "is_gluten_free")
    search_fields = ("name", "description")
    list_editable = ("price", "is_featured", "is_available")
    prepopulated_fields = {"slug": ("name",)}


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("line_total",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer_name", "order_type", "total_amount", "payment_status", "status", "created_at")
    list_filter = ("status", "order_type", "payment_status", "payment_method", "created_at")
    search_fields = ("order_number", "customer_name", "customer_email", "customer_phone")
    list_editable = ("status", "payment_status")
    inlines = [OrderItemInline]
    readonly_fields = ("order_number", "razorpay_order_id", "razorpay_payment_id", "razorpay_signature", "created_at", "updated_at")
    actions = ["mark_preparing", "mark_ready", "mark_completed"]

    @admin.action(description="Mark selected orders as Preparing")
    def mark_preparing(self, request, queryset):
        queryset.update(status="preparing")

    @admin.action(description="Mark selected orders as Ready")
    def mark_ready(self, request, queryset):
        queryset.update(status="ready")

    @admin.action(description="Mark selected orders as Completed")
    def mark_completed(self, request, queryset):
        queryset.update(status="completed", payment_status="paid")


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_percent", "flat_discount", "min_order_amount", "is_active", "valid_until")
    list_filter = ("is_active",)
    search_fields = ("code", "description")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("confirmation_code", "guest_name", "date", "time_slot", "party_size", "seating_area", "status")
    list_filter = ("status", "date", "seating_area", "occasion")
    search_fields = ("confirmation_code", "guest_name", "guest_email", "guest_phone")
    list_editable = ("status",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("author_name", "menu_item", "rating", "is_approved", "created_at")
    list_filter = ("rating", "is_approved")
    list_editable = ("is_approved",)
    search_fields = ("author_name", "title", "comment")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "is_resolved", "created_at")
    list_filter = ("is_resolved",)
    list_editable = ("is_resolved",)
    search_fields = ("name", "email", "subject", "message")


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "session_key", "updated_at")
    inlines = [CartItemInline]
