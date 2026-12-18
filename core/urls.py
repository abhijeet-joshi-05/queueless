"""
All the addresses (URLs) of QueueLess.

Each line connects a web address to a view function in views.py.
"""

from django.urls import path

from . import views

urlpatterns = [
    # Public pages
    path("", views.home, name="home"),
    path("businesses/", views.business_list, name="business_list"),
    path("businesses/<int:business_id>/", views.business_detail, name="business_detail"),

    # Accounts
    path("register/", views.register_customer, name="register_customer"),
    path("register/business/", views.register_business, name="register_business"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Customer
    path("dashboard/", views.customer_dashboard, name="customer_dashboard"),
    path("businesses/<int:business_id>/take-token/", views.take_token, name="take_token"),
    path("tokens/<int:token_id>/cancel/", views.cancel_my_token, name="cancel_my_token"),
    path("api/tokens/<int:token_id>/", views.token_status_api, name="token_status_api"),

    # Business owner
    path("business/dashboard/", views.business_dashboard, name="business_dashboard"),
    path("business/profile/", views.business_profile, name="business_profile"),
    path("business/queue/<str:action>/", views.queue_control, name="queue_control"),
    path("business/call-next/", views.call_next, name="call_next"),
    path("business/tokens/<int:token_id>/<str:action>/", views.token_action, name="token_action"),
    path("api/business/queue/", views.business_queue_api, name="business_queue_api"),

    # Contact us
    path("feedback/", views.feedback_view, name="feedback"),

    # Site owner (superuser only)
    path("site-control/", views.site_control, name="site_control"),
    path(
        "site-control/business/<int:business_id>/toggle/",
        views.toggle_business_visibility,
        name="toggle_business_visibility",
    ),
    path(
        "site-control/feedback/<int:feedback_id>/read/",
        views.mark_feedback_read,
        name="mark_feedback_read",
    ),
]
