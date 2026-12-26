import asyncio

import pytest
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator

from config.asgi import application
from matches.engine import advance, broadcast

pytestmark = [pytest.mark.asyncio, pytest.mark.django_db(transaction=True)]


async def bowl(n):
    msgs = await sync_to_async(advance)("demo", n)
    await broadcast("demo", msgs)
    return msgs


async def receive_seqs(comm, n):
    return [(await comm.receive_json_from(timeout=2))["seq"] for _ in range(n)]


async def test_replay_then_live_in_order_without_duplicates():
    await bowl(5)
    comm = WebsocketCommunicator(application, "/ws?matchId=demo&since=2")
    connected, _ = await comm.connect()
    assert connected
    assert await receive_seqs(comm, 3) == [3, 4, 5]  # replay of missed balls
    await bowl(2)
    first = await comm.receive_json_from(timeout=2)
    assert first["type"] == "ball" and first["seq"] == 6
    assert await receive_seqs(comm, 1) == [7]
    assert await comm.receive_nothing(timeout=0.3)
    await comm.disconnect()


async def test_reconnect_with_last_seq_gets_only_missed_balls():
    await bowl(3)
    comm = WebsocketCommunicator(application, "/ws?matchId=demo&since=0")
    await comm.connect()
    assert await receive_seqs(comm, 3) == [1, 2, 3]
    await comm.disconnect()
    await bowl(4)  # bowled while the fan was offline
    comm = WebsocketCommunicator(application, "/ws?matchId=demo&since=3")
    await comm.connect()
    assert await receive_seqs(comm, 4) == [4, 5, 6, 7]
    assert await comm.receive_nothing(timeout=0.3)
    await comm.disconnect()


async def test_duplicate_live_message_is_dropped_and_gap_is_filled():
    msgs = await bowl(2)
    comm = WebsocketCommunicator(application, "/ws?matchId=demo&since=0")
    await comm.connect()
    assert await receive_seqs(comm, 2) == [1, 2]
    await broadcast("demo", msgs)  # same balls again: must not be re-sent
    assert await comm.receive_nothing(timeout=0.3)
    later = await sync_to_async(advance)("demo", 3)  # seqs 3,4,5 stored...
    await broadcast("demo", [later[-1]])  # ...but only 5 is broadcast
    assert await receive_seqs(comm, 3) == [3, 4, 5]
    await comm.disconnect()


async def test_many_clients_all_get_the_ball():
    await sync_to_async(advance)("demo", 1)
    comms = [WebsocketCommunicator(application, "/ws?matchId=demo&since=1") for _ in range(5)]
    await asyncio.gather(*(c.connect() for c in comms))
    await bowl(1)
    assert [(await c.receive_json_from(timeout=2))["seq"] for c in comms] == [2] * 5
    await asyncio.gather(*(c.disconnect() for c in comms))


async def test_unknown_match_or_bad_since_is_rejected():
    await sync_to_async(advance)("demo", 1)
    for path in ("/ws?matchId=nope&since=0", "/ws?matchId=demo&since=abc"):
        comm = WebsocketCommunicator(application, path)
        connected, _ = await comm.connect()
        assert not connected
