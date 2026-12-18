"""
Send the two real QueueLess emails to Abhi's own Gmail address.

This uses the app's own notification functions, so it tests the real code
path (not a copy of it):

  1. send_confirmation_email()  -> "Your token T001 at ..."
  2. send_approaching_email()   -> "Almost your turn - token T001"

Run it with:
    python send_real_emails.py
"""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "queueless.settings")
django.setup()

from django.contrib.auth.models import User  # noqa: E402

from core import notifications, services  # noqa: E402
from core.models import Business, EmailNotification, Token  # noqa: E402

MY_EMAIL = "abjoshi2005@gmail.com"


def clean_up():
    """Remove the test business, its tokens and the test user."""
    Business.objects.filter(name="QueueLess Demo Counter").delete()
    User.objects.filter(username="abhi_real_test").delete()


print("=" * 60)
print("1. Making test data")
print("=" * 60)

clean_up()

# The customer is Abhi himself, so the emails go to his real inbox
customer = User.objects.create_user(
    username="abhi_real_test",
    email=MY_EMAIL,
    password="test12345",
    first_name="Abhi",
)
owner = User.objects.create_user(
    username="abhi_real_owner",
    email=MY_EMAIL,
    password="test12345",
)

business = Business.objects.create(
    name="QueueLess Demo Counter",
    owner=owner,
    description="A demo counter for testing real emails.",
    address="Pune",
    contact_number="9876500009",
    average_service_time=10,
    is_open=True,
)

# Two other customers wait in front, so the numbers look realistic
for name in ["Person One", "Person Two"]:
    other = User.objects.create_user(username=name.lower().replace(" ", "_"), password="test12345")
    services.generate_token(business, other)

print("business:", business.name)
print("customer email:", customer.email)

print()
print("=" * 60)
print("2. Real email: your queue number")
print("=" * 60)

my_token = services.generate_token(business, customer)
print("token:", my_token.token_number, "| position:", my_token.queue_position())
sent = notifications.send_confirmation_email(my_token)
print("confirmation email sent:", sent)

print()
print("=" * 60)
print("3. Real email: your turn is approaching")
print("=" * 60)

sent = notifications.send_approaching_email(my_token, EmailNotification.TYPE_APPROACHING_1)
print("approaching email sent:", sent)

print()
print("=" * 60)
print("4. What the notification history saved")
print("=" * 60)

records = EmailNotification.objects.filter(token=my_token).order_by("id")
print("records for this token:", records.count())
for record in records:
    print("  -", record.channel, "|", record.notification_type, "|", record.status, "|", record.detail)

print()
print("=" * 60)
print("5. Cleaning up test data")
print("=" * 60)

clean_up()
print("test business, tokens and users deleted")
print()
print("Done. Check the inbox of", MY_EMAIL)
