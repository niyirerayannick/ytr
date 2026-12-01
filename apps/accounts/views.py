from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET

from apps.core.rate_limit import is_rate_limited

from .forms import EmailAuthenticationForm, ProfileForm, RegistrationForm

User = get_user_model()


def _send_verification_email(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    verification_url = request.build_absolute_uri(
        reverse("accounts:verify_email", args=(uid, token))
    )
    send_mail(
        _("Verify your YTR account"),
        (
            _("Hi %(name)s,") % {"name": user.profile.display_name}
            + "\n\n"
            + _("Please verify your email address to activate your YTR account:")
            + f"\n\n{verification_url}\n\n"
            + _("If you did not create this account, you can safely ignore this email.")
        ),
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )


class YTRLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST" and is_rate_limited(
            request,
            scope="login",
            limit=settings.RATELIMIT_LOGIN_LIMIT,
            window_seconds=settings.RATELIMIT_WINDOW_SECONDS,
        ):
            messages.error(request, _("Too many sign-in attempts. Please try again later."))
            response = super().get(request, *args, **kwargs)
            response.status_code = 429
            return response
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        else:
            self.request.session.set_expiry(0)
        return response


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    if request.method == "POST":
        if is_rate_limited(
            request,
            scope="registration",
            limit=settings.RATELIMIT_REGISTRATION_LIMIT,
            window_seconds=settings.RATELIMIT_WINDOW_SECONDS,
        ):
            messages.error(request, _("Too many sign-up attempts. Please try again later."))
            return render(request, "accounts/register.html", {"form": RegistrationForm()}, status=429)
        form = RegistrationForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip()
            if not User.objects.filter(email__iexact=email).exists():
                user = form.save()
                _send_verification_email(request, user)
            messages.success(
                request,
                _(
                    "If an account can be created with this email address, "
                    "you will receive an email with the next steps."
                ),
            )
            return redirect("accounts:login")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    profile_record = request.user.profile
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=profile_record)
        if form.is_valid():
            form.save()
            messages.success(request, _("Your profile has been updated."))
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=profile_record)
    return render(request, "accounts/profile.html", {"form": form, "profile": profile_record})


@require_GET
def verify_email(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.filter(pk=uid).first()
    except (TypeError, ValueError, OverflowError):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save(update_fields=["is_active"])
        return render(
            request,
            "accounts/verification.html",
            {"verified": True},
        )
    else:
        return render(
            request,
            "accounts/verification.html",
            {"verified": False},
            status=400,
        )
