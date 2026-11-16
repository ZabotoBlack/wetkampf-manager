import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_asgi_app = get_asgi_application()

from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

from competition.routing import websocket_urlpatterns as competition_ws  # noqa: E402
from tournament.routing import websocket_urlpatterns as tournament_ws  # noqa: E402

# Browsers send the session cookie with cross-site WebSocket handshakes too: only accept
# handshakes whose Origin is one of ALLOWED_HOSTS.
application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AllowedHostsOriginValidator(AuthMiddlewareStack(URLRouter(competition_ws + tournament_ws))),
})
