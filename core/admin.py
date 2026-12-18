"""
Django admin setup.

The admin site is a ready-made back office at /admin/ where you can look at
and change every record. Handy while learning how the data fits together.
"""

from django.contrib import admin

from .models import Business, EmailNotification, Feedback, Token


@admin.action(description="Hide the selected businesses from the site")
def hide_businesses(modeladmin, request, queryset):
    """Take businesses off the site without deleting anything."""
    queryset.update(is_hidden=True)


@admin.action(description="Put the selected businesses back on the site")
def unhide_businesses(modeladmin, request, queryset):
    """Show hidden businesses again."""
    queryset.update(is_hidden=False)


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "owner",
        "average_service_time",
        "is_open",
        "is_paused",
        "is_hidden",
        "created_at",
    ]
    list_filter = ["is_open", "is_paused", "is_hidden"]
    search_fields = ["name", "address", "owner__username"]
    actions = [hide_businesses, unhide_businesses]


@admin.register(Token)
class TokenAdmin(admin.ModelAdmin):
    list_display = ["token_number", "business", "customer", "status", "token_date", "created_at"]
    list_filter = ["status", "token_date", "business"]
    search_fields = ["token_number", "customer__username", "business__name"]
    date_hierarchy = "token_date"


@admin.register(EmailNotification)
class EmailNotificationAdmin(admin.ModelAdmin):
    list_display = ["token", "channel", "notification_type", "status", "sent_at"]
    list_filter = ["channel", "notification_type", "status"]
    search_fields = ["token__token_number"]


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "is_read", "created_at"]
    list_filter = ["is_read"]
    search_fields = ["name", "email", "message"]
    readonly_fields = ["created_at"]
