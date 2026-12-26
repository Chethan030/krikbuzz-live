import pytest
from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator

from ai.commentary import group_name
from config.asgi import application
from matches.engine import get_demo_match

pytestmark = [pytest.mark.asyncio, pytest.mark.django_db(transaction=True)]


async def test_commentary_is_pushed_on_its_own_socket():
    await sync_to_async(get_demo_match)()
    ws = WebsocketCommunicator(application, "/ws/commentary?matchId=demo")
    connected, _ = await ws.connect()
    assert connected
    msg = {"seq": 7, "match_id": "demo", "text": "Lovely shot.", "source": "llm"}
    await get_channel_layer().group_send(group_name("demo"), {"type": "commentary.message", "message": msg})
    got = await ws.receive_json_from(timeout=2)
    assert got == {"type": "commentary", **msg}
    await ws.disconnect()


async def test_unknown_match_is_closed():
    ws = WebsocketCommunicator(application, "/ws/commentary?matchId=nope")
    connected, code = await ws.connect()
    assert not connected and code == 4004
