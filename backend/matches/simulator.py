"""The background loop: one scripted ball every INTERVAL seconds, forever, holding the Redis lock."""
import asyncio
import logging
import time

from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import close_old_connections

from ai import commentary

from .engine import DEMO_ID, advance, broadcast
from .lock import LocalLock, RedisLock

log = logging.getLogger(__name__)
INTERVAL = 2.5
LOCK_KEY = "krikbuzz:simulator:demo"


def _advance_one():
    close_old_connections()  # drop a dead DB connection (e.g. after a Postgres restart)
    try:
        return advance(DEMO_ID)
    finally:
        close_old_connections()


def make_lock():
    if settings.REDIS_URL:
        import redis.asyncio as redis

        return RedisLock(redis.from_url(settings.REDIS_URL), LOCK_KEY, ttl=10)
    log.warning("REDIS_URL not set: running without the simulator lock (local dev only)")
    return LocalLock()


async def run(lock, interval=INTERVAL, max_balls=None):
    produced = 0
    said_waiting = False
    while max_balls is None or produced < max_balls:
        if not await lock.acquire():
            if not said_waiting:
                log.info("another simulator holds the lock; waiting")
                said_waiting = True
            await asyncio.sleep(interval)
            continue
        log.info("simulator lock acquired")
        next_at = time.monotonic()
        try:
            while max_balls is None or produced < max_balls:
                if not await lock.renew():
                    log.warning("lost the simulator lock")
                    break
                try:
                    msgs = await sync_to_async(_advance_one)()
                    await broadcast(DEMO_ID, msgs)
                    commentary.schedule(DEMO_ID, msgs)  # background: the feed never waits for the LLM
                    produced += len(msgs)
                except Exception:  # keep the loop alive; a DB/Redis hiccup should not stop the match
                    log.exception("simulator tick failed")
                next_at += interval  # fixed schedule, so slow ticks do not drift the 2.5 s rhythm
                await asyncio.sleep(max(0, next_at - time.monotonic()))
        finally:
            await lock.release()
    return produced
