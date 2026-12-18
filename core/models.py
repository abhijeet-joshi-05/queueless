"""
Database models for QueueLess.

Four tables:
  Business          - a shop, clinic or salon that runs a queue
  Token             - one customer's place in a queue
  EmailNotification - a record of every alert we sent, so we never repeat one
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Business(models.Model):
    """A business that gives out tokens (clinic, salon, repair centre...)."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="businesses",
        help_text="The user account that manages this business.",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    contact_number = models.CharField(max_length=20, blank=True)

    # How long one customer usually takes, in minutes
    average_service_time = models.PositiveIntegerField(
        default=10,
        help_text="Average minutes needed to serve one customer.",
    )

    is_open = models.BooleanField(default=False)
    is_paused = models.BooleanField(default=False)

    # A hidden business is taken off the site by the site owner.
    # Nothing is deleted: customers already in its queue are still served.
    is_hidden = models.BooleanField(
        default=False,
        help_text="Hidden businesses do not appear on the site and cannot give new tokens.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Businesses"

    def __str__(self):
        return self.name

    # ------------------------------------------------------------------
    # Small helper methods used by the views and templates
    # ------------------------------------------------------------------

    def can_issue_tokens(self):
        """A business can give tokens only when it is open, not paused and not hidden."""
        if self.is_open is False:
            return False
        if self.is_paused is True:
            return False
        if self.is_hidden is True:
            return False
        return True

    def queue_status_label(self):
        """A short word for the current state, used in badges."""
        if self.is_hidden:
            return "Hidden"
        if not self.is_open:
            return "Closed"
        if self.is_paused:
            return "Paused"
        return "Open"

    def waiting_tokens(self):
        """All tokens that are still waiting, oldest first."""
        return self.tokens.filter(status=Token.STATUS_WAITING).order_by("created_at")

    def serving_token(self):
        """The one token being served right now, or None."""
        return self.tokens.filter(status=Token.STATUS_SERVING).first()

    def waiting_count(self):
        """How many customers are waiting."""
        return self.waiting_tokens().count()


class Token(models.Model):
    """One customer's place in one business's queue."""

    STATUS_WAITING = "WAITING"
    STATUS_SERVING = "SERVING"
    STATUS_COMPLETED = "COMPLETED"
    STATUS_CANCELLED = "CANCELLED"
    STATUS_SKIPPED = "SKIPPED"
    STATUS_ABSENT = "ABSENT"

    STATUS_CHOICES = [
        (STATUS_WAITING, "Waiting"),
        (STATUS_SERVING, "Serving"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_SKIPPED, "Skipped"),
        (STATUS_ABSENT, "Absent"),
    ]

    # Statuses that still count as "in the queue"
    ACTIVE_STATUSES = [STATUS_WAITING, STATUS_SERVING]

    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="tokens",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tokens",
    )

    # Example: T015
    token_number = models.CharField(max_length=10)

    # The day the token belongs to, so numbers restart each day
    token_date = models.DateField(default=timezone.localdate)

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_WAITING,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["business", "token_date", "status"]),
            models.Index(fields=["customer", "status"]),
        ]
        constraints = [
            # The same token number cannot appear twice for one business on one day
            models.UniqueConstraint(
                fields=["business", "token_date", "token_number"],
                name="unique_token_number_per_business_per_day",
            ),
        ]

    def __str__(self):
        return f"{self.token_number} - {self.business.name}"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def is_active(self):
        """True while the token is waiting or being served."""
        if self.status in self.ACTIVE_STATUSES:
            return True
        return False

    def customers_ahead(self):
        """How many waiting customers were created before this token."""
        if self.status != self.STATUS_WAITING:
            return 0
        return self.business.tokens.filter(
            status=self.STATUS_WAITING,
            created_at__lt=self.created_at,
        ).count()

    def queue_position(self):
        """Position in the queue: waiting customers ahead + 1."""
        return self.customers_ahead() + 1

    def estimated_wait_minutes(self):
        """Waiting time = customers ahead x average service time."""
        ahead = self.customers_ahead()
        return ahead * self.business.average_service_time

    def status_badge_class(self):
        """Colour name for this status. Templates use it as badge-<name> (see style.css)."""
        colours = {
            self.STATUS_WAITING: "warning",
            self.STATUS_SERVING: "primary",
            self.STATUS_COMPLETED: "success",
            self.STATUS_CANCELLED: "secondary",
            self.STATUS_SKIPPED: "dark",
            self.STATUS_ABSENT: "danger",
        }
        return colours.get(self.status, "secondary")


class EmailNotification(models.Model):
    """A record of one alert we sent for one token.

    We check this table before sending, so the same alert never goes twice.
    """

    CHANNEL_EMAIL = "EMAIL"
    CHANNEL_SMS = "SMS"

    CHANNEL_CHOICES = [
        (CHANNEL_EMAIL, "Email"),
        (CHANNEL_SMS, "SMS"),
    ]

    TYPE_CONFIRMATION = "CONFIRMATION"
    TYPE_APPROACHING_1 = "APPROACHING_1"
    TYPE_APPROACHING_2 = "APPROACHING_2"
    TYPE_CALLED = "CALLED"

    TYPE_CHOICES = [
        (TYPE_CONFIRMATION, "Token confirmation"),
        (TYPE_APPROACHING_1, "First approaching alert"),
        (TYPE_APPROACHING_2, "Second approaching alert"),
        (TYPE_CALLED, "Your turn now"),
    ]

    STATUS_SENT = "SENT"
    STATUS_FAILED = "FAILED"

    STATUS_CHOICES = [
        (STATUS_SENT, "Sent"),
        (STATUS_FAILED, "Failed"),
    ]

    token = models.ForeignKey(
        Token,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    channel = models.CharField(
        max_length=10,
        choices=CHANNEL_CHOICES,
        default=CHANNEL_EMAIL,
    )
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_SENT)
    detail = models.CharField(max_length=255, blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]
        constraints = [
            # One alert of each type, per token, per channel
            models.UniqueConstraint(
                fields=["token", "channel", "notification_type"],
                name="unique_notification_per_token_channel_type",
            ),
        ]

    def __str__(self):
        return f"{self.notification_type} ({self.channel}) for {self.token.token_number}"


class Feedback(models.Model):
    """A message a visitor sent through the Contact us form."""

    name = models.CharField(max_length=100)
    email = models.EmailField()
    message = models.TextField()

    # The site owner ticks this once the message has been read
    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Feedback"

    def __str__(self):
        return f"{self.name} - {self.created_at:%d %b %Y}"
