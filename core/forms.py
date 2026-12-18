"""
Forms for QueueLess.

Django forms check the input for us (required fields, valid email,
password rules) and show friendly error messages on the page.
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Business, Feedback


class CustomerRegisterForm(UserCreationForm):
    """Sign up form for customers."""

    email = forms.EmailField(
        required=True,
        help_text="We send your token details to this address.",
    )
    first_name = forms.CharField(max_length=50, required=False, label="Your name")

    class Meta:
        model = User
        fields = ["username", "first_name", "email", "password1", "password2"]

    def clean_email(self):
        """Two accounts cannot use the same email address."""
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class BusinessRegisterForm(UserCreationForm):
    """Sign up form for business owners: account details plus business details."""

    email = forms.EmailField(required=True)
    business_name = forms.CharField(max_length=120, label="Business name")
    address = forms.CharField(max_length=255, required=False)
    contact_number = forms.CharField(max_length=20, required=False, label="Contact number")
    average_service_time = forms.IntegerField(
        min_value=1,
        max_value=240,
        initial=10,
        label="Average service time (minutes)",
    )

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_business_name(self):
        name = self.cleaned_data["business_name"].strip()
        if Business.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("A business with this name already exists.")
        return name


class BusinessOnlyForm(forms.Form):
    """Business details only, for a user who is already logged in.

    The account already exists, so we do not ask for a username or password.
    """

    business_name = forms.CharField(max_length=120, label="Business name")
    address = forms.CharField(max_length=255, required=False)
    contact_number = forms.CharField(max_length=20, required=False, label="Contact number")
    average_service_time = forms.IntegerField(
        min_value=1,
        max_value=240,
        initial=10,
        label="Average service time (minutes)",
    )

    def clean_business_name(self):
        name = self.cleaned_data["business_name"].strip()
        if Business.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("A business with this name already exists.")
        return name


class BusinessProfileForm(forms.ModelForm):
    """Edit the business profile."""

    class Meta:
        model = Business
        fields = ["name", "description", "address", "contact_number", "average_service_time"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_average_service_time(self):
        minutes = self.cleaned_data["average_service_time"]
        if minutes < 1:
            raise forms.ValidationError("Service time must be at least 1 minute.")
        if minutes > 240:
            raise forms.ValidationError("Service time cannot be more than 240 minutes.")
        return minutes


class LoginForm(forms.Form):
    """Simple login form: username and password."""

    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)


class FeedbackForm(forms.ModelForm):
    """The Contact us form on the site."""

    class Meta:
        model = Feedback
        fields = ["name", "email", "message"]
        widgets = {
            "message": forms.Textarea(
                attrs={"rows": 5, "placeholder": "How can we help you?"}
            ),
        }

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 5:
            raise forms.ValidationError("Please write a little more so we can help.")
        return message
