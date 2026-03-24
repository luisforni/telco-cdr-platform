import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer

logger = logging.getLogger(__name__)

GROUP_NAME = "alerts"


class AlertConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        if not self.scope["user"].is_authenticated:
            await self.close(code=4001)
            return

        await self.channel_layer.group_add(GROUP_NAME, self.channel_name)
        await self.accept()
        logger.info("WS connected: %s", self.channel_name)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(GROUP_NAME, self.channel_name)
        logger.info("WS disconnected: %s (code=%s)", self.channel_name, close_code)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
        except json.JSONDecodeError:
            return

        if data.get("action") == "ping":
            await self.send(text_data=json.dumps({"action": "pong"}))

    async def alert_message(self, event):
        await self.send(text_data=json.dumps(event))
