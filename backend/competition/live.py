"""Live push for the competition screens: one WebSocket group per competition.

The socket only says "something happened, the events cursor is now N"; screens then fetch
``/events?cursor=`` over HTTP as before. Permissions and catch-up after a reconnect stay in
one place (the HTTP API), and a lost message costs at most one polling interval.
"""
from __future__ import annotations

import logging

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from rest_framework.exceptions import AuthenticationFailed

from .auth import identity_for
from .runtime import CompetitionNotFound, Runtime, registry

logger = logging.getLogger(__name__)
CLOSE_UNAUTHORISED = 4401


def group_name(competition_id: str) -> str:
    return f"wk.{competition_id}"     # ids are [a-z0-9-], valid in channel group names


def changed(runtime: Runtime) -> None:
    """Tell the open screens of this competition that new events exist."""
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(group_name(runtime.competition_id),
                                        {"type": "wk.changed", "cursor": runtime.desk.cursor})
    except Exception:    # a push failure must never fail the command; polling catches up
        logger.exception("live push failed for %s", runtime.competition_id)


class CompetitionEventsConsumer(AsyncJsonWebsocketConsumer):
    """``/ws/v2/competitions/<cid>/events`` for staff, the competition's clubs and seats."""

    group: str | None = None

    async def connect(self):
        self.cid = self.scope["url_route"]["kwargs"]["cid"]
        cursor = await self._authorise()
        if cursor is None:
            await self.close(code=CLOSE_UNAUTHORISED)
            return
        self.group = group_name(self.cid)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_json({"type": "changed", "cursor": cursor})

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def wk_changed(self, event):
        await self.send_json({"type": "changed", "cursor": event["cursor"]})

    @database_sync_to_async
    def _authorise(self) -> int | None:
        """The HTTP API's rule (``identity_for`` + ``may_access``); returns the current cursor."""
        try:
            identity = identity_for(self.scope.get("session"), self.scope.get("user"))
        except (AuthenticationFailed, KeyError):
            return None
        if identity is None or not identity.may_access(self.cid):
            return None
        try:
            return registry.get(self.cid).desk.cursor
        except CompetitionNotFound:
            return None
