"""WebSocket /ws/chat?matchId=<id>: pushes {"type":"chat", ...message} for every new chat message.

Kept separate from /ws because the contract says every /ws message is a ball with an increasing seq.
Read-only: messages are sent with POST so the rate limit and moderation live in one place.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from matches.models import Match

from .views import chat_group


@database_sync_to_async
def match_exists(match_id):
    return Match.objects.filter(id=match_id).exists()


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        qs = parse_qs(self.scope.get("query_string", b"").decode())
        self.match_id = (qs.get("matchId") or ["demo"])[0]
        self.group = None
        if not await match_exists(self.match_id):
            await self.close(code=4004)
            return
        self.group = chat_group(self.match_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        pass  # sending goes through POST /api/matches/:id/chat

    async def chat_message(self, event):
        await self.send_json({"type": "chat", **event["message"]})
