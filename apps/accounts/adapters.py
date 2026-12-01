from django.contrib.auth import get_user_model
from django.shortcuts import render

from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter


class YTRSocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            return

        email = (sociallogin.user.email or "").strip()
        verified_email = any(
            address.verified and address.email.casefold() == email.casefold()
            for address in sociallogin.email_addresses
        )
        if not email or not verified_email:
            raise ImmediateHttpResponse(
                render(
                    request,
                    "socialaccount/authentication_error.html",
                    status=403,
                )
            )

        process = (sociallogin.state or {}).get("process", "login")
        if process == "connect":
            current_email = (request.user.email or "").strip()
            if (
                not request.user.is_authenticated
                or current_email.casefold() != email.casefold()
            ):
                raise ImmediateHttpResponse(
                    render(
                        request,
                        "socialaccount/authentication_error.html",
                        status=403,
                    )
                )
            return

        User = get_user_model()
        if User._default_manager.filter(email__iexact=email).exists():
            raise ImmediateHttpResponse(
                render(
                    request,
                    "socialaccount/authentication_error.html",
                    {"account_link_required": True},
                    status=409,
                )
            )

        if request.user.is_authenticated:
            raise ImmediateHttpResponse(
                render(
                    request,
                    "socialaccount/authentication_error.html",
                    status=400,
                )
            )
