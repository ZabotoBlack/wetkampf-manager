import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "1" if "pytest" in sys.modules else "0") == "1"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-insecure-change-me"  # noqa: S105 - local DEBUG only; production must set it
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DEBUG is false")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get(
    "DJANGO_ALLOWED_HOSTS", ""
).split(",") if h.strip()]
if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be set when DEBUG is false")

CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get(
    "DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost,http://127.0.0.1"
).split(",") if o.strip()]
if DEBUG:   # `npm run dev`: the Vite proxy keeps the browser's Origin (port 3000)
    CSRF_TRUSTED_ORIGINS += ["http://localhost:3000", "http://127.0.0.1:3000"]

INSTALLED_APPS = [
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "channels",
    "rest_framework",
    "tournament",
    "competition",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "frontend_dist"],
    "APP_DIRS": True,
    "OPTIONS": {
        "context_processors": [
            "django.template.context_processors.debug",
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ],
    },
}]

DATABASES = {
    "default": dj_database_url.config(
        default=os.environ.get(
            "DATABASE_URL",
            "sqlite:///" + str(BASE_DIR / "build.sqlite3"),
        ),
        # Close after every request. Under ASGI each request gets a thread of its own, so a connection kept
        # open is never used again, and Postgres refuses everybody after 100 of them.
        conn_max_age=0,
    ),
}

AUTH_USER_MODEL = "tournament.User"

LANGUAGE_CODE = "de-de"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Vite outputs hashed filenames into frontend_dist/assets/ and references them
# from index.html as /static/assets/<name>-<hash>.{js,css}. The tuple form below
# preserves the "assets/" prefix during collectstatic so URLs line up. We don't
# use ManifestStaticFilesStorage because Vite already does the hashing.
_assets_dir = BASE_DIR / "frontend_dist" / "assets"
STATICFILES_DIRS = [("assets", _assets_dir)] if _assets_dir.exists() else []
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # The competition views (WkView) check roles themselves; anything else needs a login.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    # Domain errors (PermissionDenied, InvalidState, ValueError …) → 403/409/422/404.
    "EXCEPTION_HANDLER": "competition.errors.exception_handler",
}

# Competition workflow (backend/competition)
# E-judge tolerance: a spread larger than this between E marks is flagged to the D1 judge.
WK_E_TOLERANCE = os.environ.get("E_TOLERANCE", "0.5") or None
# Behind Caddy, the client address comes from X-Forwarded-For (login rate limits).
WK_TRUST_PROXY = os.environ.get("TRUST_PROXY", "0").lower() in ("1", "true", "yes")

CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
}

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Content Security Policy (Django 6). Everything is served from this origin: the SPA
# bundle (Tailwind compiled at build time), the Django admin and the API. Inline style
# *attributes* are allowed for React style={{...}}; inline scripts and <style> blocks are not.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF],
    "style-src-attr": [CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
# Static files are only used by this site (no Access-Control-Allow-Origin: *).
WHITENOISE_ALLOW_ALL_ORIGINS = False
# Vite names every file in assets/ by its content hash: browsers may keep them forever
# (index.html itself is never cached, see config/urls.py).
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/static/assets/"
# Outside DEBUG the site is HTTPS-only (secure cookies above). Caddy terminates TLS;
# Django also redirects plain HTTP and sends HSTS. The container healthcheck calls
# /api/health directly over HTTP, so it is exempt from the redirect.
SECURE_SSL_REDIRECT = not DEBUG and os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
SECURE_REDIRECT_EXEMPT = [r"^api/health$"]
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
# Not includeSubDomains/preload: the app may run on one subdomain of a club domain
# whose other subdomains it does not control, and preloading cannot be undone.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
