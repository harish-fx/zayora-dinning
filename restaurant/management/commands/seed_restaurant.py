from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from restaurant.models import (
    Category,
    MenuItem,
    Order,
    OrderItem,
    PromoCode,
    Reservation,
    Review,
    UserProfile,
)


CATEGORIES = [
    ("Starters & Bites", "starters-bites", "Crisp coastal plates, pepper roasts, and heritage tiffin bites.", 1),
    ("Dosas & Tiffin", "dosas-tiffin", "Stone-ground heirloom rice crêpes crisped in cultured cow ghee.", 2),
    ("Biryanis & Rice", "biryanis-rice", "Seeraga samba biryanis slow-sealed over charcoal embers.", 3),
    ("Curries & Mains", "curries-mains", "Chettinad reductions, Malabar coastal stews, and flaky parottas.", 4),
    ("Desserts", "desserts", "Chilled tender coconut payasam, jigarthanda, and warm temple sweets.", 5),
    ("Filter Coffee & Drinks", "drinks", "Brass-davara degree coffee and botanical South Indian coolers.", 6),
]

MENU_ITEMS = [
    # Starters & Bites
    {
        "category": "starters-bites",
        "name": "Ghee Roast Podi Idli",
        "description": "Pillow-soft mini idlis tossed in house-ground gunpowder milagai podi, golden cow ghee, and crisp curry leaves.",
        "price": "320.00",
        "prep_time_minutes": 12,
        "calories": 340,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 2,
        "is_vegetarian": True,
        "is_gluten_free": True,
    },
    {
        "category": "starters-bites",
        "name": "Chettinad Pepper Chicken Fry",
        "description": "Free-range chicken seared with freshly pounded Tellicherry black pepper, shallots, fennel, and smoked curry leaves.",
        "price": "480.00",
        "prep_time_minutes": 16,
        "calories": 420,
        "image_static": "images/zayora-hero.jpg",
        "spice_level": 3,
        "is_gluten_free": True,
    },
    {
        "category": "starters-bites",
        "name": "Karuveppilai Prawn Roast",
        "description": "Jumbo Rameshwaram tiger prawns caramelized in curry leaf masala, tamarind glaze, and crushed garlic.",
        "price": "690.00",
        "prep_time_minutes": 15,
        "calories": 360,
        "image_static": "images/zayora-hero.jpg",
        "spice_level": 2,
        "is_gluten_free": True,
    },
    {
        "category": "starters-bites",
        "name": "Crispy Vazhaipoo Vadai",
        "description": "Golden chana dal and banana blossom fritters served warm with charred coconut and ginger-tamarind chutney.",
        "price": "290.00",
        "prep_time_minutes": 12,
        "calories": 310,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 1,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    # Dosas & Tiffin
    {
        "category": "dosas-tiffin",
        "name": "Mysore Ghee Masala Dosa",
        "description": "Lacy golden dosa brushed with fiery garlic chutney and pure ghee, filled with saffron potato masala and three chutneys.",
        "price": "340.00",
        "prep_time_minutes": 12,
        "calories": 480,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 1,
        "is_vegetarian": True,
        "is_gluten_free": True,
        "is_featured": True,
    },
    {
        "category": "dosas-tiffin",
        "name": "Madurai Kari Dosa",
        "description": "Three-layered crisp dosa crowned with fluffy egg, spiced Chettinad minced mutton sukka, and red onion salna.",
        "price": "520.00",
        "prep_time_minutes": 16,
        "calories": 640,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 3,
        "is_gluten_free": True,
    },
    {
        "category": "dosas-tiffin",
        "name": "Ragi Pearl Onion Uttapam",
        "description": "Finger-millet sourdough pancake studded with caramelized sambar onions, green chili, coriander, and ginger chutney.",
        "price": "310.00",
        "prep_time_minutes": 14,
        "calories": 390,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 1,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    {
        "category": "dosas-tiffin",
        "name": "Malabar Appam & Coconut Stew",
        "description": "Lace-edged fermented rice hoppers paired with velvety cardamom coconut milk vegetable stew.",
        "price": "380.00",
        "prep_time_minutes": 15,
        "calories": 430,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    # Biryanis & Rice
    {
        "category": "biryanis-rice",
        "name": "Royal Dindigul Biryani",
        "description": "Aromatic seeraga samba rice slow-cooked with tender spiced mutton, mint, hand-ground masala, onion raita, and dalcha.",
        "price": "449.00",
        "prep_time_minutes": 20,
        "calories": 720,
        "image_static": "images/zayora-biryani.jpg",
        "spice_level": 2,
        "is_gluten_free": True,
        "is_featured": True,
    },
    {
        "category": "biryanis-rice",
        "name": "Ambur Star Chicken Biryani",
        "description": "Heritage red-chili marinated chicken dum-layered with fragrant short-grain rice, curd, and charred brinjal ennai kathirikai.",
        "price": "429.00",
        "prep_time_minutes": 18,
        "calories": 680,
        "image_static": "images/zayora-biryani.jpg",
        "spice_level": 2,
        "is_gluten_free": True,
    },
    {
        "category": "biryanis-rice",
        "name": "Kanchipuram Ghee Pongal",
        "description": "Temple-style roasted moong dal and raw rice tempered with black pepper, cumin, ginger, golden cashews, and ghee.",
        "price": "295.00",
        "prep_time_minutes": 12,
        "calories": 450,
        "image_static": "images/zayora-biryani.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_gluten_free": True,
    },
    {
        "category": "biryanis-rice",
        "name": "Jackfruit Subz Dum Biryani",
        "description": "Tender young jackfruit slow-steamed in saffron coconut gravy, seeraga samba rice, caramelized shallots, and mint.",
        "price": "399.00",
        "prep_time_minutes": 18,
        "calories": 560,
        "image_static": "images/zayora-biryani.jpg",
        "spice_level": 2,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    # Curries & Mains
    {
        "category": "curries-mains",
        "name": "Chettinad Pepper Lamb Roast",
        "description": "Slow-braised lamb medallion glazed in smoky Karaikudi pepper reduction, crispy curry leaves, and confit shallots.",
        "price": "849.00",
        "prep_time_minutes": 24,
        "calories": 690,
        "image_static": "images/zayora-hero.jpg",
        "spice_level": 3,
        "is_gluten_free": True,
    },
    {
        "category": "curries-mains",
        "name": "Kerala Fish Moilee",
        "description": "Delicate seer fish poached in golden first-press coconut milk, green chilies, ginger juliennes, and kokum essence.",
        "price": "680.00",
        "prep_time_minutes": 20,
        "calories": 540,
        "image_static": "images/zayora-hero.jpg",
        "spice_level": 1,
        "is_gluten_free": True,
    },
    {
        "category": "curries-mains",
        "name": "Malabar Parotta & Mutton Chukka",
        "description": "Flaky hand-slapped layered parottas served alongside deeply roasted dry-spiced bone-in mutton chukka and salna.",
        "price": "590.00",
        "prep_time_minutes": 20,
        "calories": 790,
        "image_static": "images/zayora-hero.jpg",
        "spice_level": 3,
    },
    {
        "category": "curries-mains",
        "name": "Kumbakonam Kadappa & Idiyappam",
        "description": "Steamed silk string hoppers with creamy moong-dal and roasted fennel potato gravy from the Cauvery delta.",
        "price": "360.00",
        "prep_time_minutes": 14,
        "calories": 420,
        "image_static": "images/zayora-dosa.jpg",
        "spice_level": 1,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    # Desserts
    {
        "category": "desserts",
        "name": "Elaneer Payasam",
        "description": "Chilled velvet dessert of tender coconut pulp, reduced cardamom milk, saffron threads, and gilded pistachio crunch.",
        "price": "299.00",
        "prep_time_minutes": 6,
        "calories": 320,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_gluten_free": True,
        "is_featured": True,
    },
    {
        "category": "desserts",
        "name": "Royal Madurai Jigarthanda",
        "description": "Signature almond-gum cooler layered with slow-reduced milk, fragrant nannari syrup, and house malai gelato.",
        "price": "280.00",
        "prep_time_minutes": 6,
        "calories": 390,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_gluten_free": True,
    },
    {
        "category": "desserts",
        "name": "Tirunelveli Wheat Halwa",
        "description": "Warm glossy dark-caramel wheat halwa simmered in pure ghee with roasted cashews and vanilla bean kulfi.",
        "price": "320.00",
        "prep_time_minutes": 8,
        "calories": 480,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
    },
    # Filter Coffee & Drinks
    {
        "category": "drinks",
        "name": "Kumbakonam Degree Filter Coffee",
        "description": "Frothed single-origin Chikmagalur peaberry decoction poured high in traditional gleaming brass davara tumbler.",
        "price": "180.00",
        "prep_time_minutes": 5,
        "calories": 95,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_gluten_free": True,
    },
    {
        "category": "drinks",
        "name": "Smoked Nannari Sarbath Spritz",
        "description": "Wild sarsaparilla root reduction shaken with fresh lime, basil seeds, and sparkling chilled tonic.",
        "price": "220.00",
        "prep_time_minutes": 5,
        "calories": 85,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 0,
        "is_vegetarian": True,
        "is_vegan": True,
        "is_gluten_free": True,
    },
    {
        "category": "drinks",
        "name": "Spiced Neer Mor Cooler",
        "description": "Chilled artisanal buttermilk infused with ginger, green chili, roasted cumin, and fragrant curry leaves.",
        "price": "160.00",
        "prep_time_minutes": 4,
        "calories": 60,
        "image_static": "images/zayora-payasam.jpg",
        "spice_level": 1,
        "is_vegetarian": True,
        "is_gluten_free": True,
    },
]


class Command(BaseCommand):
    help = "Seed ZAYORA. Fine Dining (Build by Harish) with authentic South Indian menu, promo codes, reviews, orders, reservations, and demo users."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear existing menu items, categories, reviews, orders, and reservations before reseeding.",
        )

    def handle(self, *args, **options):
        if options.get("reset"):
            OrderItem.objects.all().delete()
            Order.objects.all().delete()
            Reservation.objects.all().delete()
            Review.objects.all().delete()
            MenuItem.objects.all().delete()
            Category.objects.all().delete()

        cat_map = {}
        for name, slug, desc, order in CATEGORIES:
            cat, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={"name": name, "description": desc, "display_order": order},
            )
            cat_map[slug] = cat

        for data in MENU_ITEMS:
            cat = cat_map[data["category"]]
            MenuItem.objects.update_or_create(
                name=data["name"],
                defaults={
                    "category": cat,
                    "description": data["description"],
                    "price": Decimal(data["price"]),
                    "prep_time_minutes": data["prep_time_minutes"],
                    "calories": data["calories"],
                    "image_static": data["image_static"],
                    "spice_level": data.get("spice_level", 0),
                    "is_vegetarian": data.get("is_vegetarian", False),
                    "is_vegan": data.get("is_vegan", False),
                    "is_gluten_free": data.get("is_gluten_free", False),
                    "is_featured": data.get("is_featured", False),
                    "is_available": True,
                },
            )

        PromoCode.objects.update_or_create(
            code="ZAYORA10",
            defaults={
                "description": "10% off your South Indian feast",
                "discount_percent": 10,
                "min_order_amount": Decimal("500.00"),
                "is_active": True,
            },
        )
        PromoCode.objects.update_or_create(
            code="WELCOME10",
            defaults={
                "description": "10% off your first ZAYORA order",
                "discount_percent": 10,
                "min_order_amount": Decimal("500.00"),
                "is_active": True,
            },
        )

        # Demo staff & guest users
        admin_user, created = User.objects.get_or_create(
            username="chef_admin",
            defaults={
                "email": "concierge@zayoradining.example",
                "first_name": "Harish",
                "last_name": "Founder",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("Admin@1234")
            admin_user.save()

        demo_user, created = User.objects.get_or_create(
            username="ananya",
            defaults={
                "email": "ananya@example.com",
                "first_name": "Ananya",
                "last_name": "Krishnan",
            },
        )
        if created:
            demo_user.set_password("Guest@1234")
            demo_user.save()
        profile, _ = UserProfile.objects.get_or_create(user=demo_user)
        if not profile.phone:
            profile.phone = "+91 98401 22334"
            profile.default_address = "14 Boat Club Road, RA Puram, Chennai 600028"
            profile.save()

        if not Review.objects.exists():
            sample_reviews = [
                (
                    "Karthik Sundaram",
                    5,
                    "Pure South Indian artistry",
                    "The Dindigul Biryani and Chettinad Pepper Lamb Roast felt like a royal feast. The emerald-and-gold candlelit ambiance is unmatched.",
                    None,
                ),
                (
                    "Divya Natarajan",
                    5,
                    "Best Elaneer Payasam in Chennai",
                    "Delicate, chilled, saffron-kissed perfection. Followed by brass davara filter coffee — truly a memory, not just a meal.",
                    MenuItem.objects.filter(name__icontains="Elaneer").first(),
                ),
                (
                    "Surya Prakash",
                    5,
                    "Crisp Mysore Ghee Dosa heaven",
                    "Every chutney tasted stone-ground fresh and the warm hospitality made our anniversary evening unforgettable.",
                    None,
                ),
                (
                    "Meenakshi Iyer",
                    5,
                    "Madurai Kari Dosa was extraordinary",
                    "Rich layered textures, bold black pepper aroma, and effortless table reservation flow.",
                    None,
                ),
            ]
            for author, rating, title, comment, dish in sample_reviews:
                Review.objects.create(
                    author_name=author,
                    rating=rating,
                    title=title,
                    comment=comment,
                    menu_item=dish,
                    is_approved=True,
                )

        if not Order.objects.exists():
            biryani = MenuItem.objects.get(name="Royal Dindigul Biryani")
            dosa = MenuItem.objects.get(name="Mysore Ghee Masala Dosa")
            payasam = MenuItem.objects.get(name="Elaneer Payasam")
            coffee = MenuItem.objects.get(name="Kumbakonam Degree Filter Coffee")

            o1 = Order.objects.create(
                user=demo_user,
                customer_name="Ananya Krishnan",
                customer_email="ananya@example.com",
                customer_phone="+91 98401 22334",
                order_type="delivery",
                delivery_address="14 Boat Club Road, RA Puram, Chennai 600028",
                subtotal=Decimal("1088.00"),
                tax_amount=Decimal("54.40"),
                delivery_fee=Decimal("0.00"),
                tip_amount=Decimal("50.00"),
                total_amount=Decimal("1192.40"),
                payment_method="upi",
                payment_status="paid",
                status="preparing",
            )
            OrderItem.objects.create(order=o1, menu_item=biryani, item_name=biryani.name, unit_price=biryani.price, quantity=1)
            OrderItem.objects.create(order=o1, menu_item=dosa, item_name=dosa.name, unit_price=dosa.price, quantity=1)
            OrderItem.objects.create(order=o1, menu_item=payasam, item_name=payasam.name, unit_price=payasam.price, quantity=1)

            o2 = Order.objects.create(
                customer_name="Aravind Balaji",
                customer_email="aravind@example.com",
                customer_phone="+91 99400 77665",
                order_type="pickup",
                subtotal=Decimal("479.00"),
                tax_amount=Decimal("23.95"),
                delivery_fee=Decimal("0.00"),
                total_amount=Decimal("502.95"),
                payment_method="card",
                payment_status="paid",
                status="confirmed",
            )
            OrderItem.objects.create(order=o2, menu_item=payasam, item_name=payasam.name, unit_price=payasam.price, quantity=1)
            OrderItem.objects.create(order=o2, menu_item=coffee, item_name=coffee.name, unit_price=coffee.price, quantity=1)

        if not Reservation.objects.exists():
            today = timezone.localdate()
            Reservation.objects.create(
                user=demo_user,
                guest_name="Ananya Krishnan",
                guest_email="ananya@example.com",
                guest_phone="+91 98401 22334",
                date=today,
                time_slot="20:00",
                party_size=4,
                seating_area="patio",
                occasion="anniversary",
                special_requests="Candlelit table please.",
                status="confirmed",
            )
            Reservation.objects.create(
                guest_name="Senthil Kumar",
                guest_email="senthil@example.com",
                guest_phone="+91 98409 88112",
                date=today + timedelta(days=1),
                time_slot="19:30",
                party_size=6,
                seating_area="private",
                occasion="business",
                status="confirmed",
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded ZAYORA.: {Category.objects.count()} categories, {MenuItem.objects.count()} South Indian dishes, "
                f"{PromoCode.objects.count()} promo codes, {Order.objects.count()} orders, "
                f"and {Reservation.objects.count()} reservations."
            )
        )
