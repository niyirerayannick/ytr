from django.conf import settings
from django.middleware.locale import LocaleMiddleware
from django.utils import translation


class AuthLocaleMiddleware(LocaleMiddleware):
    def process_request(self, request):
        if request.path_info.startswith(("/accounts/", "/i18n/setlang/")):
            return super().process_request(request)

        request.LANGUAGE_CODE = settings.LANGUAGE_CODE
        translation.activate(settings.LANGUAGE_CODE)
