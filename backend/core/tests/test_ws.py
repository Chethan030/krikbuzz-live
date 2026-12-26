import pytest
from channels.testing import WebsocketCommunicator

from config.asgi import application


@pytest.mark.asyncio
async def test_ping_socket_hello_and_pong():
    comm = WebsocketCommunicator(application, "/ws/ping")
    connected, _ = await comm.connect()
    assert connected
    assert await comm.receive_json_from() == {"type": "hello"}
    await comm.send_json_to({"n": 1})
    assert await comm.receive_json_from() == {"type": "pong", "echo": {"n": 1}}
    await comm.disconnect()
