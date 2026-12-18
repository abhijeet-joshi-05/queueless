"""
Values that every template can use without asking the view for them.
"""

from django.conf import settings


def notification_settings(request):
    """Give every page the SMS switch."""
    return {
        "sms_enabled": settings.SMS_ENABLED,
    }
