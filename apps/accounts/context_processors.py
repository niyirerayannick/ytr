from django.conf import settings


def google_oauth(request):
    return {
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
        "privacy_policy_url": settings.PRIVACY_POLICY_URL,
        "terms_of_use_url": settings.TERMS_OF_USE_URL,
    }
