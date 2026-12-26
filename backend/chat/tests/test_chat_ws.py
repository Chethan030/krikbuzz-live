import pytest
from channels.testing import WebsocketCommunicator
from rest_framework.test import APIClient

from accounts.models import User
from chat import ratelimit
from config.asgi import application
from matches.engine import get_demo_match

pytestmark = [pytest.mark.asyncio, pytest.mark.django_db(transaction=True)]
PW = "Str0ng-pass-99"


def post_message(text):
    User.objects.create_user("ws@t.com", PW, name="Wsfan", role="fan")
    c = APIClient()
    token = c.post("/api/auth/login", {"email": "ws@t.com", "password": PW}, format="json").json()["token"]
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c.post("/api/matches/demo/chat", {"text": text}, format="json")


async def test_chat_message_is_pushed_over_ws(settings):
    from asgiref.sync import sync_to_async

    settings.REDIS_URL = ""
    settings.LLM_API_KEY = ""
    ratelimit.reset()
    await sync_to_async(get_demo_match)()
    ws = WebsocketCommunicator(application, "/ws/chat?matchId=demo")
    connected, _ = await ws.connect()
    assert connected
    r = await sync_to_async(post_message)("Hello stadium")
    assert r.status_code == 201
    msg = await ws.receive_json_from(timeout=2)
    assert msg["type"] == "chat" and msg["text"] == "Hello stadium" and msg["name"] == "Wsfan"
    await ws.disconnect()


async def test_unknown_match_ws_is_closed():
    ws = WebsocketCommunicator(application, "/ws/chat?matchId=nope")
    connected, code = await ws.connect()
    assert not connected and code == 4004
