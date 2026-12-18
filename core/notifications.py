"""
Notifications for QueueLess: email and optional SMS.

Two rules matter here:
  1. The same alert is never sent twice for the same token and channel.
     We check the EmailNotification table before sending.
  2. If sending fails, the queue keeps working. Every send is wrapped in
     try/except and the error is only written to the notification record.
"""

import logging
import math

import requests
from django.conf import settings
from email.utils import formataddr

from django.core.mail import EmailMessage, send_mail
from django.db import IntegrityError
from django.template.loader import render_to_string

from .models import EmailNotification, Token

logger = logging.getLogger(__name__)

# If fewer than this many people are ahead (so the customer is 1st, 2nd or 3rd),
# the first email says "the queue is short, please come now" instead of the
# normal confirmation. Change this one number to change the rule.
SHORT_QUEUE_LIMIT = 3


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def already_sent(token, channel, notification_type):
    """True if this exact alert was already sent for this token."""
    return EmailNotification.objects.filter(
        token=token,
        channel=channel,
        notification_type=notification_type,
    ).exists()


def record(token, channel, notification_type, status, detail=""):
    """Save one line in the notification history."""
    try:
        EmailNotification.objects.create(
            token=token,
            channel=channel,
            notification_type=notification_type,
            status=status,
            detail=detail[:255],
        )
    except IntegrityError:
        # Another request saved the same alert a moment earlier - that is fine
        pass


def rounds_for_minutes(target_minutes, average_service_time):
    """How many customers ahead means "about target_minutes to go".

    Rounds = ceiling(target minutes / average service time)
    """
    if average_service_time < 1:
        average_service_time = 1
    return math.ceil(target_minutes / average_service_time)


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------


def send_email(token, notification_type, subject, message):
    """Send one email about a token, at most once."""
    if already_sent(token, EmailNotification.CHANNEL_EMAIL, notification_type):
        return False

    customer = token.customer
    if not customer.email:
        record(
            token,
            EmailNotification.CHANNEL_EMAIL,
            notification_type,
            EmailNotification.STATUS_FAILED,
            "Customer has no email address",
        )
        return False

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[customer.email],
            fail_silently=False,
        )
        record(
            token,
            EmailNotification.CHANNEL_EMAIL,
            notification_type,
            EmailNotification.STATUS_SENT,
        )
        return True
    except Exception as error:
        # An email problem must never break the queue
        logger.warning("Email failed for token %s: %s", token.token_number, error)
        record(
            token,
            EmailNotification.CHANNEL_EMAIL,
            notification_type,
            EmailNotification.STATUS_FAILED,
            str(error),
        )
        return False


def send_confirmation_email(token):
    """Email the customer their new token details.

    1st, 2nd and 3rd in line get a "queue is short, come now" email instead.
    """
    ahead = token.customers_ahead()
    wait = token.estimated_wait_minutes()
    name = token.customer.first_name or token.customer.username

    if ahead < SHORT_QUEUE_LIMIT:
        # Short queue: tell the customer to come to the business now
        subject = f"QueueLess: The queue is short - please come now (token {token.token_number})"
        message = (
            f"Hello {name},\n\n"
            f"Your token for {token.business.name} is {token.token_number}.\n"
            f"The queue is short right now. People ahead of you: {ahead}\n\n"
            f"Please come to {token.business.name} now so you do not miss your turn.\n\n"
            f"Thank you for using QueueLess.\n"
        )
    else:
        # Normal confirmation for 4th in line and later
        subject = f"QueueLess: Your token {token.token_number} at {token.business.name}"
        message = (
            f"Hello {name},\n\n"
            f"Your token for {token.business.name} is {token.token_number}.\n"
            f"People ahead of you: {ahead}\n"
            f"Estimated waiting time: about {wait} minutes\n\n"
            f"You can follow your place live on your dashboard.\n\n"
            f"Thank you for using QueueLess.\n"
        )

    sent = send_email(token, EmailNotification.TYPE_CONFIRMATION, subject, message)

    # The short-queue customer was already told to come now, so mark the
    # "coming up" and "almost your turn" alerts as done. already_sent() will
    # then skip them later.
    if sent and ahead < SHORT_QUEUE_LIMIT:
        mark_alerts_covered(token)

    return sent


def mark_alerts_covered(token):
    """Save the two approaching alerts as done (email) for this token."""
    alert_types = [
        EmailNotification.TYPE_APPROACHING_1,
        EmailNotification.TYPE_APPROACHING_2,
    ]
    for alert_type in alert_types:
        record(
            token,
            EmailNotification.CHANNEL_EMAIL,
            alert_type,
            EmailNotification.STATUS_SENT,
            "Covered by the short-queue email",
        )


def send_approaching_email(token, notification_type):
    """Email the customer that their turn is getting close."""
    position = token.queue_position()
    wait = token.estimated_wait_minutes()

    if notification_type == EmailNotification.TYPE_APPROACHING_1:
        subject = f"QueueLess: Your token {token.token_number} is coming up"
    else:
        subject = f"QueueLess: Almost your turn - token {token.token_number}"

    message = (
        f"Hello {token.customer.first_name or token.customer.username},\n\n"
        f"Your token {token.token_number} at {token.business.name} is approaching.\n"
        f"People ahead of you: {position - 1}\n"
        f"Estimated waiting time: about {wait} minutes\n\n"
        f"Please stay nearby so you do not miss your turn.\n\n"
        f"Thank you for using QueueLess.\n"
    )
    return send_email(token, notification_type, subject, message)


def send_site_email(subject, message, reply_to=None, from_email=None):
    """Send one email to the site owner (feedback, hidden-business notices).

    reply_to:   the address that "Reply" in Gmail should go to (optional)
    from_email: the "From" line to show (optional, default is DEFAULT_FROM_EMAIL)

    Returns True when the email went out, False when it could not be sent.
    A failure here never breaks the page the visitor is using.
    """
    owner_email = settings.SITE_OWNER_EMAIL
    if not owner_email:
        logger.warning("SITE_OWNER_EMAIL is empty, so this email was not sent")
        return False

    if not from_email:
        from_email = settings.DEFAULT_FROM_EMAIL

    # EmailMessage is like send_mail, but it also lets us set Reply-To
    reply_list = []
    if reply_to:
        reply_list.append(reply_to)

    try:
        email = EmailMessage(
            subject=subject,
            body=message,
            from_email=from_email,
            to=[owner_email],
            reply_to=reply_list,
        )
        email.send(fail_silently=False)
        return True
    except Exception as error:
        logger.warning("Site email failed: %s", error)
        return False


def send_feedback_email(feedback):
    """Email a Contact us message to the site owner."""
    subject = f"QueueLess feedback from {feedback.name}"
    message = (
        f"A visitor sent a message through the Contact us form.\n\n"
        f"Name: {feedback.name}\n"
        f"Email: {feedback.email}\n"
        f"Sent: {feedback.created_at:%d %b %Y, %I:%M %p}\n\n"
        f"Message:\n{feedback.message}\n\n"
        f"You can also read it on the Site Control page.\n"
    )

    # Gmail only lets us send from our own account, so the address stays ours,
    # but the name shows the visitor: "Meera via QueueLess <our address>".
    our_address = settings.EMAIL_HOST_USER or settings.SITE_OWNER_EMAIL
    shown_from = formataddr((f"{feedback.name} via QueueLess", our_address))

    # Pressing Reply in Gmail now writes straight to the visitor's email
    return send_site_email(
        subject,
        message,
        reply_to=feedback.email,
        from_email=shown_from,
    )


def send_business_hidden_email(business):
    """Tell a business owner that their business was taken off the site."""
    owner = business.owner
    if not owner.email:
        logger.warning("Owner of %s has no email, notice not sent", business.name)
        return False

    waiting = business.waiting_count()
    serving = business.serving_token()

    if waiting > 0 or serving is not None:
        queue_line = (
            f"Your queue is still running: {waiting} customer(s) waiting"
        )
        if serving is not None:
            queue_line = queue_line + f" and token {serving.token_number} being served"
        queue_line = queue_line + ".\nPlease serve them as usual."
    else:
        queue_line = "Your queue was empty, so nobody is affected."

    subject = f"QueueLess: {business.name} is no longer listed"
    message = (
        f"Hello {owner.first_name or owner.username},\n\n"
        f"Your business {business.name} has been taken off the QueueLess site "
        f"by the site owner.\n\n"
        f"What this means:\n"
        f"- New customers cannot find it or take a new token.\n"
        f"- {queue_line}\n"
        f"- Nothing was deleted. Your tokens and history are safe.\n\n"
        f"If you think this was a mistake, reply to this email or use the "
        f"Contact us button on the site.\n\n"
        f"Thank you for using QueueLess.\n"
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[owner.email],
            fail_silently=False,
        )
        return True
    except Exception as error:
        logger.warning("Hidden notice failed: %s", error)
        return False


def send_called_email(token):
    """Email the customer that it is their turn right now."""
    subject = f"QueueLess: It is your turn now - token {token.token_number}"
    message = (
        f"Hello {token.customer.first_name or token.customer.username},\n\n"
        f"It is your turn now at {token.business.name}.\n"
        f"Your token {token.token_number} is being called.\n\n"
        f"Please go to the counter.\n\n"
        f"Thank you for using QueueLess.\n"
    )
    return send_email(token, EmailNotification.TYPE_CALLED, subject, message)


# ---------------------------------------------------------------------------
# Optional SMS (Fast2SMS)
# ---------------------------------------------------------------------------


def send_sms(token, message):
    """Send an SMS only when SMS is enabled and a key is set."""
    if settings.SMS_ENABLED is False:
        return False
    if not settings.FAST2SMS_API_KEY:
        return False

    phone = token.customer.profile_phone() if hasattr(token.customer, "profile_phone") else ""
    if not phone:
        return False

    try:
        response = requests.post(
            "https://www.fast2sms.com/dev/bulkV2",
            headers={
                "authorization": settings.FAST2SMS_API_KEY,
                "Content-Type": "application/json",
            },
            json={
                "route": "q",
                "message": message,
                "numbers": phone,
                "flash": 0,
            },
            timeout=10,
        )
        if response.status_code == 200:
            return True
        logger.warning("SMS failed with status %s", response.status_code)
        return False
    except Exception as error:
        logger.warning("SMS failed: %s", error)
        return False


# ---------------------------------------------------------------------------
# The main entry point
# ---------------------------------------------------------------------------


def check_and_send_approaching_alerts(token):
    """Look at how long this token still has to wait and send alerts.

    Called after every queue change (new token, call next, complete...).
    """
    if token.status != Token.STATUS_WAITING:
        return

    wait = token.estimated_wait_minutes()
    service_time = token.business.average_service_time

    first_rounds = rounds_for_minutes(settings.NOTIFY_FIRST_MINUTES, service_time)
    second_rounds = rounds_for_minutes(settings.NOTIFY_SECOND_MINUTES, service_time)

    ahead = token.customers_ahead()

    # Nothing to send while the customer is still far away
    if ahead > first_rounds:
        return

    # Second alert (closer) is checked first so it is not skipped
    if ahead <= second_rounds:
        send_approaching_email(token, EmailNotification.TYPE_APPROACHING_2)
        return

    send_approaching_email(token, EmailNotification.TYPE_APPROACHING_1)


def refresh_queue_alerts(business):
    """Re-check every waiting token of a business after the queue changed."""
    for token in business.waiting_tokens():
        check_and_send_approaching_alerts(token)
