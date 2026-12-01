from django.conf import settings

from .models import SiteSettings


def site_settings(request):
    return {
        "site_settings": SiteSettings.load(),
        "kinyarwanda_enabled": settings.KINYARWANDA_ENABLED,
    }
