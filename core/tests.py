"""
Tests for QueueLess.

Run them with:
    python manage.py test

They check the rules that matter most: token numbers, cancellation,
queue position, waiting time and the notification thresholds.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from . import notifications, services
from .models import Business, EmailNotification, Feedback, Token


class QueueTestCase(TestCase):
    """Shared setup: one business and a few customers."""

    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner1",
            password="testpass123",
            email="owner1@example.com",
        )
        self.business = Business.objects.create(
            owner=self.owner,
            name="Test Clinic",
            average_service_time=10,
            is_open=True,
        )

        self.customer1 = User.objects.create_user(
            username="cust1", password="testpass123", email="cust1@example.com"
        )
        self.customer2 = User.objects.create_user(
            username="cust2", password="testpass123", email="cust2@example.com"
        )
        self.customer3 = User.objects.create_user(
            username="cust3", password="testpass123", email="cust3@example.com"
        )


class TokenGenerationTests(QueueTestCase):
    """Token numbers and the one-active-token rule."""

    def test_first_token_is_t001(self):
        token = services.generate_token(self.business, self.customer1)
        self.assertEqual(token.token_number, "T001")
        self.assertEqual(token.status, Token.STATUS_WAITING)

    def test_token_numbers_increase(self):
        first = services.generate_token(self.business, self.customer1)
        second = services.generate_token(self.business, self.customer2)
        third = services.generate_token(self.business, self.customer3)

        self.assertEqual(first.token_number, "T001")
        self.assertEqual(second.token_number, "T002")
        self.assertEqual(third.token_number, "T003")

    def test_customer_cannot_hold_two_active_tokens(self):
        services.generate_token(self.business, self.customer1)

        with self.assertRaises(services.QueueError):
            services.generate_token(self.business, self.customer1)

    def test_closed_business_cannot_issue_tokens(self):
        self.business.is_open = False
        self.business.save()

        with self.assertRaises(services.QueueError):
            services.generate_token(self.business, self.customer1)

    def test_paused_business_cannot_issue_tokens(self):
        self.business.is_paused = True
        self.business.save()

        with self.assertRaises(services.QueueError):
            services.generate_token(self.business, self.customer1)

    def test_numbers_restart_the_next_day(self):
        today = timezone.localdate()
        Token.objects.create(
            business=self.business,
            customer=self.customer1,
            token_number="T005",
            token_date=today - timedelta(days=1),
            status=Token.STATUS_COMPLETED,
        )

        token = services.generate_token(self.business, self.customer2)
        self.assertEqual(token.token_number, "T001")


class QueuePositionTests(QueueTestCase):
    """Position and waiting time maths."""

    def test_first_customer_has_position_one_and_zero_wait(self):
        token = services.generate_token(self.business, self.customer1)

        self.assertEqual(token.queue_position(), 1)
        self.assertEqual(token.customers_ahead(), 0)
        self.assertEqual(token.estimated_wait_minutes(), 0)

    def test_second_customer_waits_one_service_time(self):
        services.generate_token(self.business, self.customer1)
        second = services.generate_token(self.business, self.customer2)

        self.assertEqual(second.queue_position(), 2)
        self.assertEqual(second.estimated_wait_minutes(), 10)

    def test_position_moves_up_when_someone_is_served(self):
        services.generate_token(self.business, self.customer1)
        services.generate_token(self.business, self.customer2)
        third = services.generate_token(self.business, self.customer3)

        self.assertEqual(third.queue_position(), 3)

        # Staff calls the first customer
        services.call_next_token(self.business)

        third.refresh_from_db()
        self.assertEqual(third.queue_position(), 2)
        self.assertEqual(third.estimated_wait_minutes(), 10)


class CancellationTests(QueueTestCase):
    """Cancelling tokens."""

    def test_customer_can_cancel_waiting_token(self):
        token = services.generate_token(self.business, self.customer1)
        services.cancel_token(token, self.customer1)

        token.refresh_from_db()
        self.assertEqual(token.status, Token.STATUS_CANCELLED)

    def test_cancelled_token_stays_in_history(self):
        token = services.generate_token(self.business, self.customer1)
        services.cancel_token(token, self.customer1)

        self.assertEqual(Token.objects.filter(customer=self.customer1).count(), 1)

    def test_customer_cannot_cancel_someone_elses_token(self):
        token = services.generate_token(self.business, self.customer1)

        with self.assertRaises(services.QueueError):
            services.cancel_token(token, self.customer2)

    def test_serving_token_cannot_be_cancelled(self):
        services.generate_token(self.business, self.customer1)
        serving = services.call_next_token(self.business)

        with self.assertRaises(services.QueueError):
            services.cancel_token(serving, self.customer1)

    def test_customer_can_take_a_new_token_after_cancelling(self):
        first = services.generate_token(self.business, self.customer1)
        services.cancel_token(first, self.customer1)

        second = services.generate_token(self.business, self.customer1)
        self.assertEqual(second.status, Token.STATUS_WAITING)


class StaffActionTests(QueueTestCase):
    """Calling, completing, skipping and marking absent."""

    def test_call_next_serves_the_first_waiting_customer(self):
        first = services.generate_token(self.business, self.customer1)
        services.generate_token(self.business, self.customer2)

        serving = services.call_next_token(self.business)

        self.assertEqual(serving.id, first.id)
        self.assertEqual(serving.status, Token.STATUS_SERVING)
        self.assertIsNotNone(serving.called_at)

    def test_only_one_token_is_serving_at_a_time(self):
        services.generate_token(self.business, self.customer1)
        services.generate_token(self.business, self.customer2)

        services.call_next_token(self.business)
        services.call_next_token(self.business)

        serving_count = Token.objects.filter(
            business=self.business, status=Token.STATUS_SERVING
        ).count()
        self.assertEqual(serving_count, 1)

    def test_call_next_with_empty_queue_raises_error(self):
        with self.assertRaises(services.QueueError):
            services.call_next_token(self.business)

    def test_complete_token(self):
        services.generate_token(self.business, self.customer1)
        serving = services.call_next_token(self.business)

        services.complete_token(serving)
        serving.refresh_from_db()

        self.assertEqual(serving.status, Token.STATUS_COMPLETED)
        self.assertIsNotNone(serving.completed_at)

    def test_skip_and_absent(self):
        first = services.generate_token(self.business, self.customer1)
        second = services.generate_token(self.business, self.customer2)

        services.mark_token(first, Token.STATUS_SKIPPED)
        services.mark_token(second, Token.STATUS_ABSENT)

        first.refresh_from_db()
        second.refresh_from_db()

        self.assertEqual(first.status, Token.STATUS_SKIPPED)
        self.assertEqual(second.status, Token.STATUS_ABSENT)


class NotificationThresholdTests(QueueTestCase):
    """The two approaching-turn alerts."""

    def test_rounds_calculation(self):
        # 60 minutes with 10 minute service = 6 customers ahead
        self.assertEqual(notifications.rounds_for_minutes(60, 10), 6)
        # 20 minutes with 10 minute service = 2 customers ahead
        self.assertEqual(notifications.rounds_for_minutes(20, 10), 2)
        # Rounding up: 25 minutes with 10 minute service = 3
        self.assertEqual(notifications.rounds_for_minutes(25, 10), 3)

    def test_first_alert_sent_when_six_customers_ahead(self):
        # Create 6 customers ahead, then our test customer is the 7th
        for number in range(6):
            user = User.objects.create_user(username=f"ahead{number}", password="testpass123")
            services.generate_token(self.business, user)

        mine = services.generate_token(self.business, self.customer1)
        self.assertEqual(mine.customers_ahead(), 6)

        notifications.check_and_send_approaching_alerts(mine)

        sent = EmailNotification.objects.filter(
            token=mine,
            channel=EmailNotification.CHANNEL_EMAIL,
            notification_type=EmailNotification.TYPE_APPROACHING_1,
        ).count()
        self.assertEqual(sent, 1)

    def test_second_alert_sent_when_two_customers_ahead(self):
        for number in range(2):
            user = User.objects.create_user(username=f"ahead{number}", password="testpass123")
            services.generate_token(self.business, user)

        mine = services.generate_token(self.business, self.customer1)
        self.assertEqual(mine.customers_ahead(), 2)

        notifications.check_and_send_approaching_alerts(mine)

        sent = EmailNotification.objects.filter(
            token=mine,
            channel=EmailNotification.CHANNEL_EMAIL,
            notification_type=EmailNotification.TYPE_APPROACHING_2,
        ).count()
        self.assertEqual(sent, 1)

    def test_alert_is_not_sent_twice(self):
        for number in range(2):
            user = User.objects.create_user(username=f"ahead{number}", password="testpass123")
            services.generate_token(self.business, user)

        mine = services.generate_token(self.business, self.customer1)

        notifications.check_and_send_approaching_alerts(mine)
        notifications.check_and_send_approaching_alerts(mine)
        notifications.check_and_send_approaching_alerts(mine)

        sent = EmailNotification.objects.filter(
            token=mine,
            channel=EmailNotification.CHANNEL_EMAIL,
            notification_type=EmailNotification.TYPE_APPROACHING_2,
        ).count()
        self.assertEqual(sent, 1)

    def test_no_alert_when_far_away(self):
        # Put 10 customers ahead so the wait is long.
        # With a 5 minute service time that is 50 minutes of waiting,
        # which is more than the first alert threshold of 60 minutes
        # divided into rounds (60 / 5 = 12 rounds), so no alert yet.
        for number in range(10):
            user = User.objects.create_user(username=f"far{number}", password="testpass123")
            services.generate_token(self.business, user)

        mine = services.generate_token(self.business, self.customer1)
        self.assertEqual(mine.customers_ahead(), 10)

        notifications.check_and_send_approaching_alerts(mine)

        sent = EmailNotification.objects.filter(token=mine).count()
        self.assertEqual(sent, 0)

    def test_no_alert_for_serving_token(self):
        services.generate_token(self.business, self.customer1)
        serving = services.call_next_token(self.business)

        notifications.check_and_send_approaching_alerts(serving)

        sent = EmailNotification.objects.filter(token=serving).count()
        self.assertEqual(sent, 0)


class ShortQueueEmailTests(QueueTestCase):
    """1st, 2nd and 3rd in line get a 'queue is short, come now' email."""

    def join_queue(self, how_many_ahead):
        """Put some customers in the queue, then take our own token and email it."""
        for number in range(how_many_ahead):
            user = User.objects.create_user(
                username=f"before{number}",
                password="testpass123",
                email=f"before{number}@example.com",
            )
            services.generate_token(self.business, user)

        mine = services.generate_token(self.business, self.customer1)
        mail.outbox.clear()
        notifications.send_confirmation_email(mine)
        return mine

    def test_first_customer_gets_short_queue_email(self):
        self.join_queue(0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("queue is short", mail.outbox[0].subject)

    def test_second_customer_gets_short_queue_email(self):
        self.join_queue(1)
        self.assertIn("queue is short", mail.outbox[0].subject)

    def test_third_customer_gets_short_queue_email(self):
        self.join_queue(2)
        self.assertIn("queue is short", mail.outbox[0].subject)

    def test_fourth_customer_gets_normal_email(self):
        self.join_queue(3)
        self.assertNotIn("queue is short", mail.outbox[0].subject)
        self.assertIn("Your token", mail.outbox[0].subject)

    def test_short_queue_customer_gets_no_almost_email_later(self):
        mine = self.join_queue(2)
        mail.outbox.clear()

        # The queue moves: the alert check runs again
        notifications.check_and_send_approaching_alerts(mine)

        # No new email was sent
        self.assertEqual(len(mail.outbox), 0)

    def test_fourth_customer_still_gets_almost_email(self):
        mine = self.join_queue(3)
        mail.outbox.clear()

        notifications.check_and_send_approaching_alerts(mine)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Almost your turn", mail.outbox[0].subject)


class PageTests(QueueTestCase):
    """The main pages load and are protected properly."""

    def test_home_page_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_business_list_loads(self):
        response = self.client.get("/businesses/")
        self.assertEqual(response.status_code, 200)

    def test_business_detail_loads(self):
        response = self.client.get(f"/businesses/{self.business.id}/")
        self.assertEqual(response.status_code, 200)

    def test_customer_dashboard_needs_login(self):
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 302)

    def test_customer_dashboard_loads_after_login(self):
        self.client.login(username="cust1", password="testpass123")
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 200)

    def test_business_dashboard_loads_for_owner(self):
        self.client.login(username="owner1", password="testpass123")
        response = self.client.get("/business/dashboard/")
        self.assertEqual(response.status_code, 200)

    def test_customer_cannot_see_another_customers_token_api(self):
        token = services.generate_token(self.business, self.customer1)

        self.client.login(username="cust2", password="testpass123")
        response = self.client.get(f"/api/tokens/{token.id}/")

        self.assertEqual(response.status_code, 403)


class HideBusinessTests(QueueTestCase):
    """Hiding a business takes it off the site but keeps its queue alive."""

    def test_hidden_business_cannot_give_new_tokens(self):
        services.hide_business(self.business)
        with self.assertRaises(services.QueueError):
            services.generate_token(self.business, self.customer1)

    def test_waiting_token_survives_a_hide(self):
        token = services.generate_token(self.business, self.customer1)
        services.hide_business(self.business)
        token.refresh_from_db()
        self.assertEqual(token.status, Token.STATUS_WAITING)

    def test_owner_can_still_call_next_after_hide(self):
        token = services.generate_token(self.business, self.customer1)
        services.hide_business(self.business)
        called = services.call_next_token(self.business)
        self.assertEqual(called.id, token.id)
        self.assertEqual(called.status, Token.STATUS_SERVING)

    def test_unhide_puts_it_back(self):
        services.hide_business(self.business)
        services.unhide_business(self.business)
        self.business.refresh_from_db()
        self.assertFalse(self.business.is_hidden)
        token = services.generate_token(self.business, self.customer1)
        self.assertEqual(token.status, Token.STATUS_WAITING)

    def test_hidden_business_is_not_on_the_home_page(self):
        services.hide_business(self.business)
        response = self.client.get("/")
        self.assertNotContains(response, "Test Clinic")

    def test_hidden_business_is_not_in_the_list(self):
        services.hide_business(self.business)
        response = self.client.get("/businesses/")
        self.assertNotContains(response, "Test Clinic")

    def test_customer_with_a_token_can_still_open_the_page(self):
        services.generate_token(self.business, self.customer1)
        services.hide_business(self.business)
        self.client.force_login(self.customer1)
        response = self.client.get(f"/businesses/{self.business.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "no longer listed")

    def test_stranger_is_sent_away_from_a_hidden_business(self):
        services.hide_business(self.business)
        self.client.force_login(self.customer2)
        response = self.client.get(f"/businesses/{self.business.id}/")
        self.assertEqual(response.status_code, 302)


class SiteControlTests(QueueTestCase):
    """Only the site owner can hide businesses."""

    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser(
            username="siteadmin", password="testpass123", email="siteadmin@example.com"
        )

    def test_normal_user_cannot_open_site_control(self):
        self.client.force_login(self.customer1)
        response = self.client.get("/site-control/")
        self.assertEqual(response.status_code, 302)

    def test_superuser_can_open_site_control(self):
        self.client.force_login(self.admin)
        response = self.client.get("/site-control/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Clinic")

    def test_superuser_can_hide_a_business(self):
        self.client.force_login(self.admin)
        self.client.post(f"/site-control/business/{self.business.id}/toggle/")
        self.business.refresh_from_db()
        self.assertTrue(self.business.is_hidden)

    def test_normal_user_cannot_hide_a_business(self):
        self.client.force_login(self.customer1)
        self.client.post(f"/site-control/business/{self.business.id}/toggle/")
        self.business.refresh_from_db()
        self.assertFalse(self.business.is_hidden)


class FeedbackTests(QueueTestCase):
    """The Contact us form saves messages for the site owner."""

    def test_visitor_can_send_a_message(self):
        response = self.client.post(
            "/feedback/",
            {"name": "Meera", "email": "meera@example.com", "message": "The queue page is great."},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Feedback.objects.count(), 1)

    def test_short_message_is_rejected(self):
        self.client.post(
            "/feedback/",
            {"name": "Meera", "email": "meera@example.com", "message": "hi"},
        )
        self.assertEqual(Feedback.objects.count(), 0)

    def test_feedback_page_opens(self):
        response = self.client.get("/feedback/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Contact us")

    def test_reply_goes_to_the_visitor(self):
        # Pressing Reply on the Contact us email must write to the visitor
        mail.outbox.clear()
        self.client.post(
            "/feedback/",
            {"name": "Meera", "email": "meera@example.com", "message": "The queue page is great."},
        )
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.reply_to, ["meera@example.com"])
        self.assertIn("Meera via QueueLess", sent.from_email)
