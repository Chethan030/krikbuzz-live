"""WebSocket /ws/commentary?matchId=<id>: pushes {"type":"commentary", "seq", "text", "source"}.

A separate socket because the contract says every /ws message is a ball with an increasing seq.
`seq` says which ball the line belongs to, so the page can swap that ball's template line for it.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from matches.models import Match

from .commentary import group_name


@database_sync_to_async
def match_exists(match_id):
    return Match.objects.filter(id=match_id).exists()


class CommentaryConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        qs = parse_qs(self.scope.get("query_string", b"").decode())
        self.match_id = (qs.get("matchId") or ["demo"])[0]
        self.group = None
        if not await match_exists(self.match_id):
            await self.close(code=4004)
            return
        self.group = group_name(self.match_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        pass  # read-only

    async def commentary_message(self, event):
        await self.send_json({"type": "commentary", **event["message"]})
