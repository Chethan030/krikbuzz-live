"""Sliding-window rate limit: at most LIMIT messages per WINDOW seconds per user.

With REDIS_URL set (production) the window lives in Redis, so every Daphne worker shares it.
A Lua script makes "drop old, count, add" one atomic step, so two requests can't both slip in.
Without Redis (local dev, tests) an in-memory window is used instead.
"""
import logging
import threading
import time
import uuid
from collections import defaultdict, deque

from django.conf import settings

LIMIT = 5
WINDOW = 10.0  # seconds
log = logging.getLogger(__name__)

# KEYS[1]=zset key, ARGV: now_ms, window_ms, limit, member. Returns 0 if allowed, else ms to wait.
LUA = """
local key, now, window, limit = KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if redis.call('ZCARD', key) < limit then
  redis.call('ZADD', key, now, ARGV[4])
  redis.call('PEXPIRE', key, window)
  return 0
end
local oldest = tonumber(redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')[2])
return math.max(1, oldest + window - now)
"""

_mem = defaultdict(deque)
_mem_lock = threading.Lock()
_redis = None


def now():
    return time.time()


def reset():
    with _mem_lock:
        _mem.clear()


def _client():
    global _redis
    if _redis is None:
        import redis

        _redis = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1)
    return _redis


def _check_redis(key, t, limit, window):
    now_ms = int(t * 1000)
    wait_ms = _client().eval(LUA, 1, key, now_ms, int(window * 1000), limit, f"{now_ms}-{uuid.uuid4().hex}")
    return int(wait_ms) / 1000.0


def _check_memory(key, t, limit, window):
    with _mem_lock:
        q = _mem[key]
        while q and q[0] <= t - window:
            q.popleft()
        if len(q) < limit:
            q.append(t)
            return 0.0
        return max(0.001, q[0] + window - t)


def hit(user_id, scope="chat", limit=LIMIT, window=WINDOW):
    """Record one attempt. Returns 0 if allowed, else seconds until the next one is allowed.

    `scope` keeps separate windows per feature (chat messages, ask-the-match questions).
    """
    key = f"rl:{scope}:{user_id}"
    t = now()
    if settings.REDIS_URL:
        try:
            return _check_redis(key, t, limit, window)
        except Exception:  # Redis down: let chat keep working rather than block everyone
            log.exception("rate limit: redis unavailable, allowing message")
            return 0.0
    return _check_memory(key, t, limit, window)
