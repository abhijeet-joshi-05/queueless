"""
The queue rules of QueueLess, all in one place.

Views stay short because the real work happens in these functions:
  generate_token()   - give a customer a new token
  cancel_token()     - customer cancels a waiting token
  call_next_token()  - staff calls the next customer
  complete_token()   - staff finishes serving a token
  mark_token()       - staff marks a token skipped or absent
"""

from django.db import transaction
from django.utils import timezone

from .models import Business, Token


class QueueError(Exception):
    """A rule was broken (queue closed, duplicate token, wrong status...)."""


# ---------------------------------------------------------------------------
# Token numbers
# ---------------------------------------------------------------------------


def next_token_number(business, day):
    """Work out the next token number for a business on a given day.

    Example: if T014 is the highest today, this returns "T015".
    """
    todays_tokens = Token.objects.filter(business=business, token_date=day)

    highest = 0
    for token in todays_tokens:
        # token_number looks like "T015", so we drop the T and read the digits
        digits = token.token_number[1:]
        if digits.isdigit():
            number = int(digits)
            if number > highest:
                highest = number

    next_number = highest + 1
    # :03d pads with zeros, so 15 becomes "015"
    return "T" + str(next_number).zfill(3)


# ---------------------------------------------------------------------------
# Customer actions
# ---------------------------------------------------------------------------


def generate_token(business, customer):
    """Create a new waiting token for this customer.

    Everything happens inside one transaction with the business row locked,
    so two people clicking at the same moment cannot get the same number.
    """
    if business.can_issue_tokens() is False:
        raise QueueError("This business is not accepting new tokens right now.")

    # A customer may hold only one active token per business
    existing = Token.objects.filter(
        business=business,
        customer=customer,
        status__in=Token.ACTIVE_STATUSES,
    ).first()
    if existing is not None:
        raise QueueError("You already have an active token for this business.")

    today = timezone.localdate()

    with transaction.atomic():
        # Lock the business row until this transaction finishes
        locked_business = Business.objects.select_for_update().get(pk=business.pk)

        number = next_token_number(locked_business, today)

        token = Token.objects.create(
            business=locked_business,
            customer=customer,
            token_number=number,
            token_date=today,
            status=Token.STATUS_WAITING,
        )

    return token


def cancel_token(token, customer):
    """A customer cancels their own waiting token."""
    if token.customer_id != customer.id:
        raise QueueError("You can only cancel your own token.")

    if token.status != Token.STATUS_WAITING:
        raise QueueError("Only a waiting token can be cancelled.")

    token.status = Token.STATUS_CANCELLED
    token.save(update_fields=["status"])
    return token


# ---------------------------------------------------------------------------
# Staff actions
# ---------------------------------------------------------------------------


def call_next_token(business):
    """Move the first waiting customer to SERVING.

    Only one token can be SERVING at a time, so the current one is completed
    first if staff forgot to finish it.
    """
    with transaction.atomic():
        locked_business = Business.objects.select_for_update().get(pk=business.pk)

        current = locked_business.serving_token()
        if current is not None:
            current.status = Token.STATUS_COMPLETED
            current.completed_at = timezone.now()
            current.save(update_fields=["status", "completed_at"])

        next_token = locked_business.waiting_tokens().first()
        if next_token is None:
            raise QueueError("There is nobody waiting in the queue.")

        next_token.status = Token.STATUS_SERVING
        next_token.called_at = timezone.now()
        next_token.save(update_fields=["status", "called_at"])

    return next_token


def complete_token(token):
    """Staff finished serving this token."""
    if token.status != Token.STATUS_SERVING:
        raise QueueError("Only the token being served can be completed.")

    token.status = Token.STATUS_COMPLETED
    token.completed_at = timezone.now()
    token.save(update_fields=["status", "completed_at"])
    return token


def mark_token(token, new_status):
    """Staff marks a token SKIPPED or ABSENT."""
    allowed = [Token.STATUS_SKIPPED, Token.STATUS_ABSENT]
    if new_status not in allowed:
        raise QueueError("A token can only be marked skipped or absent.")

    if token.status not in Token.ACTIVE_STATUSES:
        raise QueueError("Only a waiting or serving token can be marked.")

    token.status = new_status
    token.completed_at = timezone.now()
    token.save(update_fields=["status", "completed_at"])
    return token


# ---------------------------------------------------------------------------
# Queue controls
# ---------------------------------------------------------------------------


def open_queue(business):
    """Open the queue for new tokens."""
    business.is_open = True
    business.is_paused = False
    business.save(update_fields=["is_open", "is_paused"])
    return business


def close_queue(business):
    """Close the queue. Waiting tokens stay, but no new tokens are given."""
    business.is_open = False
    business.is_paused = False
    business.save(update_fields=["is_open", "is_paused"])
    return business


def pause_queue(business):
    """Pause the queue. Waiting tokens are kept."""
    business.is_open = True
    business.is_paused = True
    business.save(update_fields=["is_open", "is_paused"])
    return business


# ---------------------------------------------------------------------------
# Site owner controls (superuser only)
# ---------------------------------------------------------------------------


def hide_business(business):
    """Take a business off the site without deleting anything.

    The business stops appearing in the lists and cannot give new tokens,
    but every customer already waiting or being served keeps their place.
    """
    business.is_hidden = True
    business.save(update_fields=["is_hidden"])
    return business


def unhide_business(business):
    """Put a hidden business back on the site."""
    business.is_hidden = False
    business.save(update_fields=["is_hidden"])
    return business


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def daily_stats(business, day=None):
    """Simple numbers for the business dashboard."""
    if day is None:
        day = timezone.localdate()

    todays_tokens = Token.objects.filter(business=business, token_date=day)

    stats = {
        "total": todays_tokens.count(),
        "waiting": todays_tokens.filter(status=Token.STATUS_WAITING).count(),
        "serving": todays_tokens.filter(status=Token.STATUS_SERVING).count(),
        "completed": todays_tokens.filter(status=Token.STATUS_COMPLETED).count(),
        "cancelled": todays_tokens.filter(status=Token.STATUS_CANCELLED).count(),
        "skipped": todays_tokens.filter(status=Token.STATUS_SKIPPED).count(),
        "absent": todays_tokens.filter(status=Token.STATUS_ABSENT).count(),
    }
    return stats
