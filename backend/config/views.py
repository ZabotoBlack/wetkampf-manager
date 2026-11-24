"""Site endpoints outside the competition API."""
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


@require_GET
def health(request):
    """Container healthcheck (Dockerfile, DAST)."""
    return JsonResponse({"status": "ok"})


@require_GET
@ensure_csrf_cookie
def csrf(request):
    """Sets the ``csrftoken`` cookie the SPA sends back as ``X-CSRFToken``."""
    return JsonResponse({"detail": "CSRF cookie set"})
