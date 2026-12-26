import os

import pytest

from matches.lock import LocalLock, RedisLock
from matches.models import Ball
from matches.simulator import run


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_simulator_bowls_balls_on_its_own():
    produced = await run(LocalLock(), interval=0.01, max_balls=3)
    assert produced == 3
    assert await Ball.objects.acount() == 3


@pytest.mark.asyncio
async def test_redis_lock_allows_only_one_holder():
    redis = pytest.importorskip("redis.asyncio")
    client = redis.from_url(os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6379/15"))
    try:
        await client.ping()
    except Exception:
        pytest.skip("no local Redis")
    key = "krikbuzz:test:lock"
    await client.delete(key)
    a, b = RedisLock(client, key, ttl=5), RedisLock(client, key, ttl=5)
    assert await a.acquire()
    assert not await b.acquire()  # second simulator must wait
    assert not await b.renew()
    assert await a.renew()
    await b.release()  # not the owner: does nothing
    assert not await b.acquire()
    await a.release()
    assert await b.acquire()  # free again
    await b.release()
    await client.aclose()
