"""Live push for the competition screens: one WebSocket group per competition.

The socket only says "something changed, the events cursor is now N"; screens then fetch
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

from .auth import SESSION_KEY, session_identity, staff_identity
from .runtime import CompetitionNotFound, Runtime, registry

logger = logging.getLogger(__name__)
CLOSE_UNAUTHORISED = 4401


def group_name(competition_id: str) -> str:
    return f"wk.{competition_id}"     # ids are [a-z0-9-], valid in channel group names


def events_cursor(runtime: Runtime) -> int:
    return runtime.desk.events_since(0)[1]


def changed(runtime: Runtime) -> None:
    """Tell the open screens of this competition that its state changed."""
    layer = get_channel_layer()
    if layer is None:
        return
    message = {"type": "wk.changed", "cursor": events_cursor(runtime), "seq": runtime.seq}
    try:
        async_to_sync(layer.group_send)(group_name(runtime.competition_id), message)
    except Exception:    # a push failure must never fail the command; polling catches up
        logger.exception("live push failed for %s", runtime.competition_id)


class CompetitionEventsConsumer(AsyncJsonWebsocketConsumer):
    """``/ws/v2/competitions/<cid>/events`` for staff, the competition's clubs and seats."""

    group: str | None = None

    async def connect(self):
        self.cid = self.scope["url_route"]["kwargs"]["cid"]
        start = await self._authorise()
        if start is None:
            await self.close(code=CLOSE_UNAUTHORISED)
            return
        self.group = group_name(self.cid)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_json({"type": "changed", **start})

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        pass    # the socket is one-way; commands go through the HTTP API

    async def wk_changed(self, event):
        await self.send_json({"type": "changed", "cursor": event["cursor"], "seq": event["seq"]})

    @database_sync_to_async
    def _authorise(self) -> dict | None:
        """Same rule as ``WkView.actor``: staff, or a club/seat session of this competition."""
        session = self.scope.get("session")
        data = session.get(SESSION_KEY) if session is not None else None
        try:
            if data and data.get("kind") in ("club", "seat"):
                identity = session_identity(data)
            else:
                identity = staff_identity(self.scope.get("user"))
        except (AuthenticationFailed, KeyError):
            return None
        if identity is None or (identity.kind != "staff" and identity.competition_id != self.cid):
            return None
        try:
            runtime = registry.get(self.cid)
        except CompetitionNotFound:
            return None
        return {"cursor": events_cursor(runtime), "seq": runtime.seq}
