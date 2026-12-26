"""A Redis lock so only one simulator runs, even if two processes are started.

SET key token NX EX ttl takes the lock only if nobody holds it. The holder renews it every tick;
if the holder dies, the lock expires after `ttl` seconds and another process can take over.
Renew and release only act if the stored token is still ours (checked atomically in Lua).
"""
import uuid

RENEW = """
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('expire', KEYS[1], ARGV[2]) end
return 0
"""
RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end
return 0
"""


class RedisLock:
    def __init__(self, client, key, ttl=10):
        self.client, self.key, self.ttl = client, key, ttl
        self.token = uuid.uuid4().hex

    async def acquire(self):
        return bool(await self.client.set(self.key, self.token, nx=True, ex=self.ttl))

    async def renew(self):
        return bool(await self.client.eval(RENEW, 1, self.key, self.token, self.ttl))

    async def release(self):
        await self.client.eval(RELEASE, 1, self.key, self.token)


class LocalLock:
    """Used when REDIS_URL is not set (local dev): always granted."""

    async def acquire(self):
        return True

    async def renew(self):
        return True

    async def release(self):
        pass
