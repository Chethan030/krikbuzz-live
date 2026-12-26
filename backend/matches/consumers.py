"""WebSocket /ws?matchId=<id>&since=<seq>: first replays every stored ball after `since`, then streams live.

Why there are no gaps or duplicates:
1. We join the match group BEFORE reading the database, so no live ball can slip past unseen.
   Channels handles one message at a time per socket, so live balls wait in a queue while we replay.
2. We remember the last seq sent. A live ball with seq <= last is a duplicate and is dropped.
3. If a live ball jumps ahead (seq > last + 1), we fetch the missing seqs from the database first.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .engine import group_name
from .models import Ball, Match


@database_sync_to_async
def match_exists(match_id):
    return Match.objects.filter(id=match_id).exists()


@database_sync_to_async
def balls_between(match_id, after, upto=None):
    qs = Ball.objects.filter(match_id=match_id, seq__gt=after)
    if upto is not None:
        qs = qs.filter(seq__lt=upto)
    return [b.to_message() for b in qs.order_by("seq")]


class MatchConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        qs = parse_qs(self.scope.get("query_string", b"").decode())
        self.match_id = (qs.get("matchId") or ["demo"])[0]
        try:
            self.last_seq = max(0, int((qs.get("since") or ["0"])[0]))
        except ValueError:
            self.last_seq = None
        self.group = None
        if self.last_seq is None or not await match_exists(self.match_id):
            await self.close(code=4004)
            return
        self.group = group_name(self.match_id)
        await self.channel_layer.group_add(self.group, self.channel_name)  # step 1: join first
        await self.accept()
        for msg in await balls_between(self.match_id, self.last_seq):  # then replay
            await self._send_ball(msg)

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def ball_event(self, event):
        msg = event["ball"]
        if msg["seq"] <= self.last_seq:  # step 2: duplicate
            return
        if msg["seq"] > self.last_seq + 1:  # step 3: fill a gap from the database
            for missing in await balls_between(self.match_id, self.last_seq, msg["seq"]):
                await self._send_ball(missing)
        await self._send_ball(msg)

    async def _send_ball(self, msg):
        if msg["seq"] <= self.last_seq:
            return
        await self.send_json(msg)
        self.last_seq = msg["seq"]
