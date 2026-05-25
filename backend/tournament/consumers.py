from channels.generic.websocket import AsyncJsonWebsocketConsumer


class RankingsConsumer(AsyncJsonWebsocketConsumer):
    GROUP = "rankings"

    async def connect(self):
        await self.channel_layer.group_add(self.GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.GROUP, self.channel_name)

    async def rankings_update(self, event):
        await self.send_json({"type": "update", "payload": event.get("payload", {})})
