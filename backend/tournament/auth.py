from django.contrib.auth.backends import ModelBackend

from .models import User


class PinAuthenticationBackend(ModelBackend):
    """Authenticate by PIN. Used by judges & coaches via the SPA login form."""

    def authenticate(self, request, pin=None, **kwargs):
        if not pin:
            return None
        try:
            user = User.objects.get(pin=pin, is_active=True)
        except User.DoesNotExist:
            return None
        return user
