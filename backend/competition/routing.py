from django.urls import path

from . import live

websocket_urlpatterns = [
    path("ws/v2/competitions/<slug:cid>/events", live.CompetitionEventsConsumer.as_asgi()),
]
