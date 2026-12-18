"""
Fill the database with demo data so you can try the app straight away.

Run it with:
    python manage.py seed_demo

It creates:
  - 3 businesses (clinic, salon, repair centre) with their owners
  - 4 customer accounts
  - a few waiting tokens, one serving token and some history
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Business, Token


class Command(BaseCommand):
    help = "Create demo businesses, customers and tokens."

    def handle(self, *args, **options):
        self.stdout.write("Creating demo data...")

        # ------------------------------------------------------------------
        # Business owners and their businesses
        # ------------------------------------------------------------------
        business_data = [
            {
                "username": "clinic_owner",
                "email": "clinic@example.com",
                "password": "demo12345",
                "name": "City Care Clinic",
                "description": "General physician and basic check-ups.",
                "address": "12 MG Road, Pune",
                "contact": "9876500001",
                "service_time": 10,
                "is_open": True,
            },
            {
                "username": "salon_owner",
                "email": "salon@example.com",
                "password": "demo12345",
                "name": "Style Point Salon",
                "description": "Haircuts, shaving and grooming.",
                "address": "45 FC Road, Pune",
                "contact": "9876500002",
                "service_time": 20,
                "is_open": True,
            },
            {
                "username": "repair_owner",
                "email": "repair@example.com",
                "password": "demo12345",
                "name": "QuickFix Repair Centre",
                "description": "Mobile and laptop repairs.",
                "address": "8 Station Road, Pune",
                "contact": "9876500003",
                "service_time": 15,
                "is_open": False,
            },
        ]

        businesses = []

        for data in business_data:
            owner, created = User.objects.get_or_create(
                username=data["username"],
                defaults={"email": data["email"]},
            )
            if created:
                owner.set_password(data["password"])
                owner.save()

            business, created = Business.objects.get_or_create(
                name=data["name"],
                defaults={
                    "owner": owner,
                    "description": data["description"],
                    "address": data["address"],
                    "contact_number": data["contact"],
                    "average_service_time": data["service_time"],
                    "is_open": data["is_open"],
                },
            )
            businesses.append(business)

        # ------------------------------------------------------------------
        # Customers
        # ------------------------------------------------------------------
        customer_data = [
            ("meera", "Meera", "meera@example.com"),
            ("amit", "Amit", "amit@example.com"),
            ("sneha", "Sneha", "sneha@example.com"),
            ("rahul", "Rahul", "rahul@example.com"),
        ]

        customers = []

        for username, first_name, email in customer_data:
            customer, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first_name, "email": email},
            )
            if created:
                customer.set_password("demo12345")
                customer.save()
            customers.append(customer)

        # ------------------------------------------------------------------
        # Tokens for the clinic
        # ------------------------------------------------------------------
        clinic = businesses[0]
        today = timezone.localdate()

        # Clear today's demo tokens so running the command twice is safe
        Token.objects.filter(business=clinic, token_date=today).delete()

        # One token already being served
        serving = Token.objects.create(
            business=clinic,
            customer=customers[0],
            token_number="T001",
            token_date=today,
            status=Token.STATUS_SERVING,
            called_at=timezone.now(),
        )

        # Three customers waiting
        waiting_numbers = ["T002", "T003", "T004"]
        for index in range(3):
            Token.objects.create(
                business=clinic,
                customer=customers[index + 1],
                token_number=waiting_numbers[index],
                token_date=today,
                status=Token.STATUS_WAITING,
            )

        # One finished token from earlier today
        Token.objects.create(
            business=clinic,
            customer=customers[3],
            token_number="T000",
            token_date=today,
            status=Token.STATUS_COMPLETED,
            completed_at=timezone.now(),
        )

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write("")
        self.stdout.write("Logins (password for all: demo12345)")
        self.stdout.write("  Business owner : clinic_owner")
        self.stdout.write("  Business owner : salon_owner")
        self.stdout.write("  Customer       : meera")
        self.stdout.write("  Customer       : amit")
        self.stdout.write("")
        self.stdout.write("Now serving at the clinic: " + serving.token_number)
