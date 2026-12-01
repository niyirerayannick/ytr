from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from allauth.socialaccount.forms import SignupForm as SocialSignupForm

from .models import Profile

User = get_user_model()


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label=_("Email address or username"),
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "inputmode": "email",
                "autocapitalize": "none",
                "placeholder": _("Email address"),
            }
        ),
    )
    remember_me = forms.BooleanField(label=_("Remember me"), required=False)
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": _("Email address or password is incorrect."),
        "inactive": _("Email address or password is incorrect."),
    }


class GoogleSocialSignupForm(SocialSignupForm):
    full_name = forms.CharField(label=_("Full name"), max_length=150)
    preferred_language = forms.ChoiceField(
        label=_("Preferred language"),
        choices=Profile.LANGUAGE_CHOICES,
        initial=Profile.LANGUAGE_EN,
    )
    privacy_accepted = forms.BooleanField(
        required=True,
        label=_("I agree to the Privacy Policy and Terms of Use."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        name = self.sociallogin.user.get_full_name().strip()
        if name:
            self.fields["full_name"].initial = name

    def custom_signup(self, request, user):
        super().custom_signup(request, user)
        profile = user.profile
        profile.role = Profile.ROLE_MEMBER
        profile.full_name = self.cleaned_data["full_name"].strip()
        profile.preferred_language = self.cleaned_data["preferred_language"]
        profile.privacy_accepted_at = timezone.now()
        profile.privacy_policy_version = "2026-09-01"
        profile.save(
            update_fields=[
                "role",
                "full_name",
                "preferred_language",
                "privacy_accepted_at",
                "privacy_policy_version",
                "updated_at",
            ]
        )


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(required=True, max_length=150, label=_("Full name"))
    email = forms.EmailField(
        required=True,
        label=_("Email address"),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    phone_number = forms.CharField(
        required=False,
        max_length=40,
        label=_("Phone number (optional)"),
    )
    preferred_language = forms.ChoiceField(
        choices=Profile.LANGUAGE_CHOICES,
        initial=Profile.LANGUAGE_EN,
        label=_("Preferred language"),
    )
    privacy_accepted = forms.BooleanField(
        required=True,
        label=_("I agree to the Privacy Policy and Terms of Use."),
    )
    website = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )

    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "email",
            "phone_number",
            "preferred_language",
            "password1",
            "password2",
            "privacy_accepted",
            "website",
        ]

    def clean_website(self):
        if self.cleaned_data["website"]:
            raise forms.ValidationError(
                _("We could not process this submission. Please try again.")
            )
        return ""

    def clean_privacy_accepted(self):
        if not self.cleaned_data.get("privacy_accepted"):
            raise forms.ValidationError(
                _("Please accept the privacy policy to continue.")
            )
        return True

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.is_active = False
        if commit:
            user.save()
            profile = user.profile
            profile.full_name = self.cleaned_data["full_name"]
            profile.phone_number = self.cleaned_data["phone_number"]
            profile.preferred_language = self.cleaned_data["preferred_language"]
            profile.privacy_accepted_at = timezone.now()
            profile.privacy_policy_version = "2026-09-01"
            profile.save()
        return user


class ProfileForm(forms.ModelForm):
    preferred_language = forms.ChoiceField(
        choices=[
            (Profile.LANGUAGE_EN, _("English")),
            (Profile.LANGUAGE_RW, _("Kinyarwanda")),
        ],
        label=_("Preferred language"),
    )

    class Meta:
        model = Profile
        fields = ["full_name", "phone_number", "preferred_language"]
        labels = {
            "full_name": _("Full name"),
            "phone_number": _("Phone number"),
            "preferred_language": _("Preferred language"),
        }
