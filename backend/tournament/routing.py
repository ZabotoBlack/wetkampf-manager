from django.urls import path

from . import consumers

websocket_urlpatterns = [
    path("ws/rankings", consumers.RankingsConsumer.as_asgi()),
]
