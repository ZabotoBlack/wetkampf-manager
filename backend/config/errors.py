"""Error pages: JSON under /api/ (clients expect JSON), Django's pages elsewhere."""
from django.http import JsonResponse
from django.views.defaults import page_not_found, server_error


def not_found(request, exception):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Not found.", "code": "NOT_FOUND"}, status=404)
    return page_not_found(request, exception)


def internal_error(request):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Internal server error.", "code": "SERVER_ERROR"}, status=500)
    return server_error(request)
