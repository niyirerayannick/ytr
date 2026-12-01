from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core import mail
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.contrib.auth.models import AnonymousUser, Group
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from .adapters import YTRSocialAccountAdapter
from .forms import GoogleSocialSignupForm
from .models import Profile

User = get_user_model()


class RegistrationTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_registration_creates_unverified_member_with_profile_details(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "newperson",
            "full_name": "New Person",
            "email": "newperson@example.com",
            "phone_number": "+250788123456",
            "preferred_language": "en",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "privacy_accepted": "on",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newperson")
        self.assertFalse(user.is_active)
        self.assertEqual(user.profile.role, Profile.ROLE_MEMBER)
        self.assertEqual(user.profile.full_name, "New Person")
        self.assertEqual(user.profile.phone_number, "+250788123456")
        self.assertEqual(user.profile.preferred_language, "en")
        self.assertIsNotNone(user.profile.privacy_accepted_at)
        self.assertTrue(user.profile.privacy_policy_version)

    def test_email_verification_activates_account(self):
        self.client.post(reverse("accounts:register"), {
            "username": "verifyme",
            "full_name": "Verify Me",
            "email": "verifyme@example.com",
            "preferred_language": "rw",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "privacy_accepted": "on",
        })
        user = User.objects.get(username="verifyme")
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        response = self.client.get(reverse("accounts:verify_email", args=[uid, token]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/verification.html")
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_inactive_user_cannot_log_in(self):
        self.client.post(reverse("accounts:register"), {
            "username": "newperson",
            "full_name": "New Person",
            "email": "newperson@example.com",
            "preferred_language": "en",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "privacy_accepted": "on",
        })
        response = self.client.post(reverse("accounts:login"), {
            "username": "newperson",
            "password": "a-strong-password-123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["user"].is_authenticated)

    def test_registration_honeypot_rejects_bot_submission(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "botperson",
            "full_name": "Bot Person",
            "email": "bot@example.com",
            "preferred_language": "en",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "website": "filled",
            "privacy_accepted": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="botperson").exists())

    @override_settings(RATELIMIT_REGISTRATION_LIMIT=1, RATELIMIT_WINDOW_SECONDS=3600)
    def test_registration_is_rate_limited(self):
        payload = {
            "username": "firstperson",
            "full_name": "First Person",
            "email": "first@example.com",
            "preferred_language": "en",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "privacy_accepted": "on",
        }
        self.assertEqual(self.client.post(reverse("accounts:register"), payload).status_code, 302)
        payload["username"] = "secondperson"
        payload["email"] = "second@example.com"
        self.assertEqual(self.client.post(reverse("accounts:register"), payload).status_code, 429)


class ProfileSignalTests(TestCase):
    def test_superuser_gets_admin_profile(self):
        superuser = User.objects.create_superuser("root", "root@example.com", "password123")
        self.assertEqual(superuser.profile.role, Profile.ROLE_ADMIN)

    def test_regular_user_gets_member_profile(self):
        user = User.objects.create_user("someone", "someone@example.com", "password123")
        self.assertEqual(user.profile.role, Profile.ROLE_MEMBER)


class AuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="existing",
            email="existing@example.com",
            password="a-strong-password-123",
        )

    def test_existing_user_can_sign_in_with_email_or_username(self):
        for credential in (self.user.email, self.user.username):
            response = self.client.post(
                reverse("accounts:login"),
                {"username": credential, "password": "a-strong-password-123"},
            )
            self.assertEqual(response.status_code, 302)
            self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)
            self.client.post(reverse("accounts:logout"))

    def test_incorrect_password_does_not_authenticate(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": "incorrect-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["user"].is_authenticated)

    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_email_sign_in_remains_available_without_google_credentials(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertContains(response, "Email address or username")
        self.assertContains(response, "Continue with Google")
        self.assertContains(response, "Google sign-in is not configured yet")
        self.assertContains(response, "disabled")

    def test_new_email_account_receives_only_ordinary_user_portal_group(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "groupedperson",
            "full_name": "Grouped Person",
            "email": "grouped@example.com",
            "preferred_language": "en",
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
            "privacy_accepted": "on",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="groupedperson")
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["User"])

    def test_profile_update_only_changes_the_signed_in_users_editable_fields(self):
        other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="a-strong-password-123",
        )
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:profile"), {
            "full_name": "Changed Name",
            "phone_number": "+250788123456",
            "preferred_language": "rw",
            "role": Profile.ROLE_ADMIN,
            "user_id": other_user.pk,
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.profile.refresh_from_db()
        other_user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.full_name, "Changed Name")
        self.assertEqual(self.user.profile.phone_number, "+250788123456")
        self.assertEqual(self.user.profile.preferred_language, "rw")
        self.assertEqual(self.user.profile.role, Profile.ROLE_MEMBER)
        self.assertEqual(other_user.profile.full_name, "")
        self.assertEqual(self.user.email, "existing@example.com")

    def test_profile_page_requires_authentication(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_profile_update_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.get(reverse("accounts:profile")).status_code, 200)

        response = csrf_client.post(reverse("accounts:profile"), {
            "full_name": "Changed Name",
            "phone_number": "",
            "preferred_language": "en",
        })

        self.assertEqual(response.status_code, 403)

    def test_remember_me_controls_browser_close_session(self):
        self.client.post(
            reverse("accounts:login"),
            {
                "username": self.user.email,
                "password": "a-strong-password-123",
                "remember_me": "on",
            },
        )
        self.assertFalse(self.client.session.get_expire_at_browser_close())

        self.client.post(reverse("accounts:logout"))
        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": "a-strong-password-123"},
        )
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_login_rejects_external_redirect(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.user.email,
                "password": "a-strong-password-123",
                "next": "https://attacker.example/",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("dashboard:home"))

    def test_logout_requires_post_and_ends_session(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_auth_language_selector_renders_kinyarwanda(self):
        response = self.client.post(
            reverse("set_language"),
            {"language": "rw", "next": reverse("accounts:login")},
        )
        self.assertEqual(response.status_code, 302)
        response = self.client.get(reverse("accounts:login"))
        self.assertContains(response, "Urakaza neza.")
        self.assertContains(response, "Injira")

    def test_public_page_keeps_default_language_when_auth_cookie_is_kinyarwanda(self):
        self.client.cookies["django_language"] = "rw"
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Language"], "en-us")

    @override_settings(RATELIMIT_LOGIN_LIMIT=1, RATELIMIT_WINDOW_SECONDS=3600)
    def test_login_attempts_are_rate_limited(self):
        payload = {"username": "nobody", "password": "wrong"}
        self.assertEqual(self.client.post(reverse("accounts:login"), payload).status_code, 200)
        self.assertEqual(self.client.post(reverse("accounts:login"), payload).status_code, 429)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_is_generic_and_delivers_reset_email_for_account(self):
        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": self.user.email},
        )
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)

        reset_url = next(
            line.strip()
            for line in mail.outbox[0].body.splitlines()
            if line.strip().startswith("http")
        )
        confirm_path = urlparse(reset_url).path
        initial = self.client.get(confirm_path)
        self.assertEqual(initial.status_code, 302)
        confirm_url = initial["Location"]
        self.assertIn("set-password", confirm_url)
        self.assertEqual(self.client.get(confirm_url).status_code, 200)
        updated = self.client.post(
            confirm_url,
            {
                "new_password1": "a-different-strong-password-456",
                "new_password2": "a-different-strong-password-456",
            },
        )
        self.assertRedirects(updated, reverse("accounts:password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("a-different-strong-password-456"))

        missing = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "missing@example.com"},
        )
        self.assertRedirects(missing, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)


class GoogleAuthenticationAdapterTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.adapter = YTRSocialAccountAdapter()
        self.user = User.objects.create_user(
            username="existing",
            email="existing@example.com",
            password="a-strong-password-123",
        )

    def make_sociallogin(self, email, *, verified=True, process="login", existing=False):
        from types import SimpleNamespace

        return SimpleNamespace(
            is_existing=existing,
            user=SimpleNamespace(email=email),
            email_addresses=[
                SimpleNamespace(email=email, verified=verified),
            ],
            state={"process": process},
        )

    def make_request(self, path="/accounts/google/login/callback/"):
        request = self.factory.get(path)
        request.user = AnonymousUser()
        return request

    def test_new_google_identity_requires_verified_email(self):
        from allauth.core.exceptions import ImmediateHttpResponse

        with self.assertRaises(ImmediateHttpResponse) as error:
            with patch(
                "apps.accounts.adapters.render",
                return_value=HttpResponse(status=403),
            ):
                self.adapter.pre_social_login(
                    self.make_request(),
                    self.make_sociallogin("new@example.com", verified=False),
                )
        self.assertEqual(error.exception.response.status_code, 403)

        result = self.adapter.pre_social_login(
            self.make_request(),
            self.make_sociallogin("new@example.com"),
        )
        self.assertIsNone(result)

    def test_google_signup_creates_an_ordinary_member_account(self):
        from allauth.account.models import EmailAddress
        from allauth.socialaccount.models import SocialAccount, SocialLogin

        email = "google-new@example.com"
        sociallogin = SocialLogin(
            user=User(username="google-new", email=email, first_name="Google", last_name="Member"),
            account=SocialAccount(provider="google", uid="google-new-id"),
            email_addresses=[
                EmailAddress(email=email, verified=True, primary=True),
            ],
        )
        form = GoogleSocialSignupForm(
            data={
                "email": email,
                "username": "google-new",
                "full_name": "Google Member",
                "preferred_language": "en",
                "privacy_accepted": "on",
            },
            sociallogin=sociallogin,
        )
        self.assertTrue(form.is_valid(), form.errors)

        request = self.make_request("/accounts/3rdparty/signup/")
        request.session = self.client.session
        user = form.save(request)
        user.refresh_from_db()

        self.assertEqual(user.email, email)
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["User"])
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.profile.role, Profile.ROLE_MEMBER)
        self.assertEqual(user.profile.full_name, "Google Member")
        self.assertIsNotNone(user.profile.privacy_accepted_at)
        self.assertTrue(
            SocialAccount.objects.filter(
                user=user,
                provider="google",
                uid="google-new-id",
            ).exists()
        )
        self.assertTrue(
            EmailAddress.objects.filter(
                user=user,
                email=email,
                verified=True,
                primary=True,
            ).exists()
        )

    def test_returning_google_identity_completes_login(self):
        from allauth.account.models import EmailAddress
        from allauth.core.context import request_context
        from allauth.socialaccount.helpers import complete_social_login
        from allauth.socialaccount.models import SocialAccount, SocialLogin
        from django.contrib.messages.storage.fallback import FallbackStorage

        SocialAccount.objects.create(
            user=self.user,
            provider="google",
            uid="google-existing-id",
        )
        EmailAddress.objects.create(
            user=self.user,
            email=self.user.email,
            verified=True,
            primary=True,
        )
        sociallogin = SocialLogin(
            user=User(username="google-temporary", email=self.user.email),
            account=SocialAccount(
                provider="google",
                uid="google-existing-id",
            ),
            email_addresses=[
                EmailAddress(email=self.user.email, verified=True, primary=True),
            ],
        )
        request = self.make_request()
        request.session = self.client.session
        request._messages = FallbackStorage(request)

        with request_context(request):
            response = complete_social_login(request, sociallogin)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(request.user.pk, self.user.pk)

    def test_matching_local_email_cannot_be_auto_linked(self):
        from allauth.core.exceptions import ImmediateHttpResponse

        User.objects.create_user(
            username="local",
            email="local@example.com",
            password="a-strong-password-123",
        )
        with self.assertRaises(ImmediateHttpResponse) as error:
            with patch(
                "apps.accounts.adapters.render",
                return_value=HttpResponse(status=409),
            ):
                self.adapter.pre_social_login(
                    self.make_request(),
                    self.make_sociallogin("local@example.com"),
                )
        self.assertEqual(error.exception.response.status_code, 409)

    def test_cancelled_google_authentication_shows_recovery_page(self):
        response = self.client.get(reverse("socialaccount_login_cancelled"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "socialaccount/login_cancelled.html")

    def test_account_connections_page_uses_shared_auth_layout(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("socialaccount_connections"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="auth-card"')

    def test_explicit_connection_requires_authenticated_matching_email(self):
        from allauth.core.exceptions import ImmediateHttpResponse

        request = self.factory.post("/accounts/google/login/")
        request.user = self.user
        self.assertIsNone(
            self.adapter.pre_social_login(
                request,
                self.make_sociallogin("existing@example.com", process="connect"),
            )
        )
        with self.assertRaises(ImmediateHttpResponse):
            with patch(
                "apps.accounts.adapters.render",
                return_value=HttpResponse(status=403),
            ):
                self.adapter.pre_social_login(
                    request,
                    self.make_sociallogin("other@example.com", process="connect"),
                )

    @override_settings(
        GOOGLE_OAUTH_ENABLED=True,
        SOCIALACCOUNT_PROVIDERS={
            "google": {
                "APPS": [
                    {"client_id": "test-client", "secret": "test-secret", "key": ""}
                ],
                "SCOPE": ["openid", "email", "profile"],
                "OAUTH_PKCE_ENABLED": True,
            }
        },
    )
    def test_google_sign_in_is_initiated_by_csrf_protected_post(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertContains(response, 'method="post"')
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertNotContains(response, "test-client")

        csrf_client = Client(enforce_csrf_checks=True)
        denied = csrf_client.post("/accounts/google/login/")
        self.assertEqual(denied.status_code, 403)

        page = csrf_client.get(reverse("accounts:login"))
        csrf_token = page.cookies["csrftoken"].value
        start = csrf_client.post(
            "/accounts/google/login/",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(start.status_code, 302)
        self.assertIn("state", parse_qs(urlparse(start["Location"]).query))

        callback = csrf_client.get(
            "/accounts/google/login/callback/?code=unused&state=deliberately-invalid"
        )
        self.assertTemplateUsed(
            callback,
            "socialaccount/authentication_error.html",
        )
        self.assertNotIn("_auth_user_id", csrf_client.session)
