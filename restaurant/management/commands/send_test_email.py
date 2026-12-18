from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.mail import send_mail


class Command(BaseCommand):
    help = "Verify Gmail SMTP configuration by sending a test email from ZAYORA. Fine Dining."

    def add_arguments(self, parser):
        parser.add_argument("recipient", type=str, help="Email address to send the test email to")

    def handle(self, *args, **options):
        recipient = options["recipient"]
        mode = "LIVE Gmail SMTP" if settings.GMAIL_ENABLED else "Console fallback (set EMAIL_HOST_USER & EMAIL_HOST_PASSWORD)"
        self.stdout.write(f"Email mode: {mode}")
        send_mail(
            subject="ZAYORA. Fine Dining — Gmail Notification Test",
            message="Hello! Gmail notifications are successfully configured for ZAYORA. Fine Dining (Build by Harish).",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        self.stdout.write(self.style.SUCCESS(f"Test email dispatched to {recipient}."))
