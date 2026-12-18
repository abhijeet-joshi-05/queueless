"""
All the pages and actions of QueueLess.

Each function here is one page (or one button press).
The heavy queue rules live in services.py, and notifications in notifications.py.
"""

import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import notifications, services
from .forms import (
    BusinessOnlyForm,
    BusinessProfileForm,
    BusinessRegisterForm,
    CustomerRegisterForm,
    FeedbackForm,
    LoginForm,
)
from .models import Business, EmailNotification, Feedback, Token


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def get_my_business(user):
    """The business this user owns, or None."""
    return Business.objects.filter(owner=user).first()


# ---------------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------------


def home(request):
    """Home page: what QueueLess does and the list of businesses."""
    # Hidden businesses are left out of the site completely
    businesses = Business.objects.filter(is_hidden=False)

    search = request.GET.get("q", "").strip()
    if search:
        businesses = businesses.filter(name__icontains=search)

    # The token card in the hero shows the logged-in user's real active token.
    # If the user is not logged in, or has no active token, it stays empty.
    # A token that is being served right now also counts as active.
    my_token = None
    if request.user.is_authenticated:
        my_token = (
            Token.objects.filter(customer=request.user, status__in=Token.ACTIVE_STATUSES)
            .select_related("business")
            .order_by("created_at")
            .first()
        )

    context = {
        "businesses": businesses,
        "search": search,
        "total_businesses": Business.objects.filter(is_hidden=False).count(),
        "open_businesses": Business.objects.filter(
            is_hidden=False, is_open=True, is_paused=False
        ).count(),
        "my_token": my_token,
    }
    return render(request, "core/home.html", context)


def business_list(request):
    """All businesses, with an optional search box."""
    businesses = Business.objects.filter(is_hidden=False)

    search = request.GET.get("q", "").strip()
    if search:
        businesses = businesses.filter(name__icontains=search)

    return render(request, "core/business_list.html", {"businesses": businesses, "search": search})


def business_detail(request, business_id):
    """One business: its details, queue status and the take-token button."""
    business = get_object_or_404(Business, pk=business_id)

    my_token = None
    if request.user.is_authenticated:
        my_token = Token.objects.filter(
            business=business,
            customer=request.user,
            status__in=Token.ACTIVE_STATUSES,
        ).first()

    # A hidden business is not listed, but a customer who already holds a
    # token there can still open this page and follow their place.
    if business.is_hidden and my_token is None:
        messages.info(request, "This business is no longer listed on QueueLess.")
        return redirect("business_list")

    # Wait for a new customer = people waiting x minutes per customer
    waiting_count = business.waiting_count()
    estimated_wait = waiting_count * business.average_service_time

    context = {
        "business": business,
        "my_token": my_token,
        "waiting_count": waiting_count,
        "estimated_wait": estimated_wait,
        "serving": business.serving_token(),
    }
    return render(request, "core/business_detail.html", context)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


def register_customer(request):
    """Customer sign up."""
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = CustomerRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = form.cleaned_data["email"]
            user.first_name = form.cleaned_data.get("first_name", "")
            user.save()
            login(request, user)
            messages.success(request, "Welcome to QueueLess! Your account is ready.")
            return redirect("customer_dashboard")
    else:
        form = CustomerRegisterForm()

    return render(request, "core/register_customer.html", {"form": form})


def register_business(request):
    """Business owner sign up: creates the account and the business together.

    Two kinds of people can land here:
    - a visitor with no account: the form makes the account and the business
    - a logged-in customer: the form only asks for the business details,
      and the business is added to the account they are already using
    """
    # A logged-in user who already owns a business has nothing to do here
    if request.user.is_authenticated and get_my_business(request.user) is not None:
        messages.info(request, "You already have a business.")
        return redirect("business_dashboard")

    if request.method == "POST":
        if request.user.is_authenticated:
            # Logged in: only the business part of the form is used
            form = BusinessOnlyForm(request.POST)
            if form.is_valid():
                Business.objects.create(
                    owner=request.user,
                    name=form.cleaned_data["business_name"],
                    address=form.cleaned_data.get("address", ""),
                    contact_number=form.cleaned_data.get("contact_number", ""),
                    average_service_time=form.cleaned_data["average_service_time"],
                )
                messages.success(request, "Your business is registered. Open your queue when ready.")
                return redirect("business_dashboard")
        else:
            # Visitor: make the account and the business together
            form = BusinessRegisterForm(request.POST)
            if form.is_valid():
                user = form.save(commit=False)
                user.email = form.cleaned_data["email"]
                user.save()

                Business.objects.create(
                    owner=user,
                    name=form.cleaned_data["business_name"],
                    address=form.cleaned_data.get("address", ""),
                    contact_number=form.cleaned_data.get("contact_number", ""),
                    average_service_time=form.cleaned_data["average_service_time"],
                )

                login(request, user)
                messages.success(request, "Your business is registered. Open your queue when ready.")
                return redirect("business_dashboard")
    else:
        if request.user.is_authenticated:
            form = BusinessOnlyForm()
        else:
            form = BusinessRegisterForm()

    return render(
        request,
        "core/register_business.html",
        {"form": form, "already_logged_in": request.user.is_authenticated},
    )


def login_view(request):
    """One login page for both customers and business owners."""
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]
            user = authenticate(request, username=username, password=password)

            if user is not None:
                login(request, user)
                # Business owners go to their dashboard, customers to theirs
                if get_my_business(user) is not None:
                    return redirect("business_dashboard")
                return redirect("customer_dashboard")

            messages.error(request, "Wrong username or password. Please try again.")
    else:
        form = LoginForm()

    return render(request, "core/login.html", {"form": form})


def logout_view(request):
    """Log the user out and go home."""
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("home")


# ---------------------------------------------------------------------------
# Customer pages
# ---------------------------------------------------------------------------


@login_required
def customer_dashboard(request):
    """Customer home: active token, live position and token history."""
    active_tokens = Token.objects.filter(
        customer=request.user,
        status__in=Token.ACTIVE_STATUSES,
    ).order_by("created_at")

    history = Token.objects.filter(customer=request.user).exclude(
        status__in=Token.ACTIVE_STATUSES
    ).order_by("-created_at")[:20]

    # Add the live numbers to each active token
    active_list = []
    for token in active_tokens:
        active_list.append(
            {
                "token": token,
                "position": token.queue_position(),
                "wait": token.estimated_wait_minutes(),
                "ahead": token.customers_ahead(),
            }
        )

    context = {
        "active_tokens": active_list,
        "history": history,
    }
    return render(request, "core/customer_dashboard.html", context)


@login_required
@require_POST
def take_token(request, business_id):
    """Customer presses "Get token"."""
    business = get_object_or_404(Business, pk=business_id)

    try:
        token = services.generate_token(business, request.user)
    except services.QueueError as error:
        messages.error(request, str(error))
        return redirect("business_detail", business_id=business.id)

    # Confirmation email, but never let a failure stop the token
    notifications.send_confirmation_email(token)

    messages.success(
        request,
        f"Your token is {token.token_number}. You are number {token.queue_position()} in the queue.",
    )
    return redirect("customer_dashboard")


@login_required
@require_POST
def cancel_my_token(request, token_id):
    """Customer cancels their own waiting token."""
    token = get_object_or_404(Token, pk=token_id)

    try:
        services.cancel_token(token, request.user)
        messages.success(request, f"Token {token.token_number} was cancelled.")
        notifications.refresh_queue_alerts(token.business)
    except services.QueueError as error:
        messages.error(request, str(error))

    return redirect("customer_dashboard")


@login_required
def token_status_api(request, token_id):
    """Live numbers for one token, used by the 5-second polling."""
    token = get_object_or_404(Token, pk=token_id)

    # A customer may only see their own token
    if token.customer_id != request.user.id:
        return JsonResponse({"error": "Not allowed"}, status=403)

    data = {
        "token_number": token.token_number,
        "status": token.status,
        "position": token.queue_position(),
        "wait_minutes": token.estimated_wait_minutes(),
        "ahead": token.customers_ahead(),
        "business": token.business.name,
        "queue_open": token.business.is_open,
        "queue_paused": token.business.is_paused,
    }
    return JsonResponse(data)


# ---------------------------------------------------------------------------
# Business pages
# ---------------------------------------------------------------------------


@login_required
def business_dashboard(request):
    """Business home: queue controls, waiting list and today's numbers."""
    business = get_my_business(request.user)
    if business is None:
        messages.info(request, "You do not have a business yet. Register one to start.")
        return redirect("register_business")

    waiting = business.waiting_tokens()
    serving = business.serving_token()
    stats = services.daily_stats(business)

    context = {
        "business": business,
        "waiting": waiting,
        "serving": serving,
        "stats": stats,
    }
    return render(request, "core/business_dashboard.html", context)


@login_required
def business_profile(request):
    """Edit the business profile."""
    business = get_my_business(request.user)
    if business is None:
        return redirect("register_business")

    if request.method == "POST":
        form = BusinessProfileForm(request.POST, instance=business)
        if form.is_valid():
            form.save()
            messages.success(request, "Business profile updated.")
            return redirect("business_dashboard")
    else:
        form = BusinessProfileForm(instance=business)

    return render(request, "core/business_profile.html", {"form": form, "business": business})


@login_required
@require_POST
def queue_control(request, action):
    """Open, close or pause the queue."""
    business = get_my_business(request.user)
    if business is None:
        return redirect("register_business")

    if action == "open":
        services.open_queue(business)
        messages.success(request, "Queue is open. Customers can take tokens.")
    elif action == "close":
        services.close_queue(business)
        messages.info(request, "Queue closed. Waiting tokens are kept.")
    elif action == "pause":
        services.pause_queue(business)
        messages.info(request, "Queue paused. Waiting tokens are kept.")
    else:
        messages.error(request, "Unknown queue action.")

    return redirect("business_dashboard")


@login_required
@require_POST
def call_next(request):
    """Staff calls the next waiting customer."""
    business = get_my_business(request.user)
    if business is None:
        return redirect("register_business")

    try:
        token = services.call_next_token(business)
        messages.success(request, f"Now serving token {token.token_number}.")
        # Tell the customer it is their turn
        notifications.send_called_email(token)
        notifications.refresh_queue_alerts(business)
    except services.QueueError as error:
        messages.error(request, str(error))

    return redirect("business_dashboard")


@login_required
@require_POST
def token_action(request, token_id, action):
    """Staff completes, skips or marks a token absent."""
    business = get_my_business(request.user)
    if business is None:
        return redirect("register_business")

    token = get_object_or_404(Token, pk=token_id)

    # A business owner may only touch their own business's tokens
    if token.business_id != business.id:
        messages.error(request, "That token belongs to another business.")
        return redirect("business_dashboard")

    try:
        if action == "complete":
            services.complete_token(token)
            messages.success(request, f"Token {token.token_number} completed.")
        elif action == "skip":
            services.mark_token(token, Token.STATUS_SKIPPED)
            messages.info(request, f"Token {token.token_number} skipped.")
        elif action == "absent":
            services.mark_token(token, Token.STATUS_ABSENT)
            messages.info(request, f"Token {token.token_number} marked absent.")
        else:
            messages.error(request, "Unknown action.")
            return redirect("business_dashboard")

        notifications.refresh_queue_alerts(business)
    except services.QueueError as error:
        messages.error(request, str(error))

    return redirect("business_dashboard")


@login_required
def business_queue_api(request):
    """Live queue data for the business dashboard polling."""
    business = get_my_business(request.user)
    if business is None:
        return JsonResponse({"error": "No business"}, status=404)

    waiting_list = []
    for token in business.waiting_tokens():
        waiting_list.append(
            {
                "id": token.id,
                "number": token.token_number,
                "customer": token.customer.username,
                "wait": token.estimated_wait_minutes(),
            }
        )

    serving = business.serving_token()

    data = {
        "is_open": business.is_open,
        "is_paused": business.is_paused,
        "waiting_count": len(waiting_list),
        "waiting": waiting_list,
        "serving": serving.token_number if serving else None,
        "stats": services.daily_stats(business),
    }
    return JsonResponse(data)


# ---------------------------------------------------------------------------
# Site owner pages (superuser only)
# ---------------------------------------------------------------------------


def site_control(request):
    """The site owner's control room: every business and the feedback inbox."""
    if request.user.is_superuser is False:
        messages.error(request, "That page is only for the site owner.")
        return redirect("home")

    businesses = Business.objects.all().select_related("owner").order_by("name")
    feedback_messages = Feedback.objects.all()

    context = {
        "businesses": businesses,
        "feedback_messages": feedback_messages,
        "unread_count": feedback_messages.filter(is_read=False).count(),
        "hidden_count": businesses.filter(is_hidden=True).count(),
    }
    return render(request, "core/site_control.html", context)


@require_POST
def toggle_business_visibility(request, business_id):
    """Hide a business, or put it back on the site."""
    if request.user.is_superuser is False:
        messages.error(request, "That page is only for the site owner.")
        return redirect("home")

    business = get_object_or_404(Business, pk=business_id)

    if business.is_hidden:
        services.unhide_business(business)
        messages.success(request, f"{business.name} is back on the site.")
    else:
        services.hide_business(business)
        # Tell the owner their business is off the site now
        notice_sent = notifications.send_business_hidden_email(business)
        if notice_sent:
            messages.success(
                request,
                f"{business.name} is hidden and the owner has been emailed. "
                f"Customers already in its queue are still served.",
            )
        else:
            messages.warning(
                request,
                f"{business.name} is hidden, but the owner could not be emailed. "
                f"Customers already in its queue are still served.",
            )

    return redirect("site_control")


@require_POST
def mark_feedback_read(request, feedback_id):
    """Tick a feedback message as read."""
    if request.user.is_superuser is False:
        messages.error(request, "That page is only for the site owner.")
        return redirect("home")

    item = get_object_or_404(Feedback, pk=feedback_id)
    item.is_read = True
    item.save(update_fields=["is_read"])
    messages.success(request, "Message marked as read.")
    return redirect("site_control")


# ---------------------------------------------------------------------------
# Contact us
# ---------------------------------------------------------------------------


def feedback_view(request):
    """The Contact us form. Anyone can send a message.

    The message is saved in the database and also emailed to the site owner,
    so it reaches their inbox even if they are not looking at Site Control.
    """
    if request.method == "POST":
        form = FeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save()
            notifications.send_feedback_email(feedback)
            messages.success(request, "Thank you! Your message has been sent to the QueueLess team.")
            return redirect("feedback")
    else:
        # Fill in the name and email of a logged-in user for them
        initial = {}
        if request.user.is_authenticated:
            initial["name"] = request.user.first_name or request.user.username
            initial["email"] = request.user.email
        form = FeedbackForm(initial=initial)

    return render(request, "core/feedback.html", {"form": form})

