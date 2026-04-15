"""Distributed Rate Limiter - Redis-backed rate limiting for multi-instance deployments."""

import asyncio
import time
from typing import Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

try:
    import redis.asyncio as redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


LUA_RATE_LIMIT_SCRIPT = """
local key = KEYS[1]
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

-- Clear old entries
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)

-- Count current entries
local count = redis.call('ZCARD', key)

if count < limit then
    redis.call('ZADD', key, now, now .. '-' .. math.random())
    redis.call('EXPIRE', key, math.ceil(window / 1000))
    return 1
else
    return 0
end
"""


@dataclass
class DistributedRateLimitConfig:
    """Configuration for distributed rate limiting."""

    max_rpm: int = 60
    window_ms: int = 60000
    redis_url: str = "redis://localhost:6379"
    key_prefix: str = "nexus:ratelimit:"
    fallback_to_local: bool = True
    redis_timeout: float = 1.0


class DistributedRateLimiter:
    """Redis-backed distributed rate limiter with local fallback."""

    def __init__(self, config: Optional[DistributedRateLimitConfig] = None):
        self.config = config or DistributedRateLimitConfig()
        self._redis: Optional[redis.Redis] = None
        self._script_sha: Optional[str] = None
        self._local_tokens: Dict[str, float] = {}
        self._local_last_update: Dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._using_fallback = False

    async def _get_redis(self) -> Optional[redis.Redis]:
        """Get or create Redis connection."""
        if not REDIS_AVAILABLE:
            return None

        if self._redis is None:
            try:
                self._redis = redis.from_url(
                    self.config.redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                )
                await asyncio.wait_for(self._redis.ping(), timeout=self.config.redis_timeout)
                self._script_sha = await self._redis.script_load(LUA_RATE_LIMIT_SCRIPT)
                self._using_fallback = False
                logger.info("Connected to Redis for distributed rate limiting")
            except Exception as e:
                logger.warning(f"Redis connection failed: {e}, using local fallback")
                self._redis = None
                self._using_fallback = True
        return self._redis

    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()
            self._redis = None

    async def _local_acquire(self, key: str) -> bool:
        """Local rate limit implementation (fallback)."""
        async with self._lock:
            now = time.time() * 1000

            if key not in self._local_last_update:
                self._local_tokens[key] = self.config.max_rpm - 1
                self._local_last_update[key] = now
                return True

            tokens = self._local_tokens.get(key, self.config.max_rpm)
            last_update = self._local_last_update.get(key, now)

            elapsed = now - last_update
            refill = elapsed / self.config.window_ms * self.config.max_rpm
            tokens = min(self.config.max_rpm, tokens + refill)

            if tokens < 1:
                return False

            tokens -= 1
            self._local_tokens[key] = tokens
            self._local_last_update[key] = now
            return True

    async def _redis_acquire(self, key: str) -> bool:
        """Redis-backed rate limit implementation."""
        redis_client = await self._get_redis()
        if redis_client is None or self._script_sha is None:
            return await self._local_acquire(key)

        try:
            full_key = f"{self.config.key_prefix}{key}"
            now = int(time.time() * 1000)

            result = await asyncio.wait_for(
                redis_client.evalsha(
                    self._script_sha,
                    1,
                    full_key,
                    str(self.config.window_ms),
                    str(self.config.max_rpm),
                    str(now),
                ),
                timeout=self.config.redis_timeout,
            )
            return bool(result)
        except Exception as e:
            logger.warning(f"Redis rate limit error: {e}, falling back to local")
            if self.config.fallback_to_local:
                return await self._local_acquire(key)
            raise

    async def acquire(self, key: str = "default") -> bool:
        """Acquire a rate limit slot.

        Uses Redis if available, falls back to local if configured.
        """
        if self._using_fallback and self.config.fallback_to_local:
            return await self._local_acquire(key)
        return await self._redis_acquire(key)

    async def wait_for_slot(
        self, key: str = "default", timeout: float = 30.0, poll_interval: float = 0.1
    ) -> bool:
        """Wait for a rate limit slot to become available."""
        start = time.time()
        while True:
            if await self.acquire(key):
                return True
            if time.time() - start > timeout:
                return False
            await asyncio.sleep(poll_interval)

    def get_remaining_local(self, key: str = "default") -> int:
        """Get remaining requests (local only, for display purposes)."""
        return int(self._local_tokens.get(key, self.config.max_rpm))

    def is_using_fallback(self) -> bool:
        """Check if using local fallback."""
        return self._using_fallback

    async def reset(self, key: str = "default") -> None:
        """Reset rate limit for a key."""
        self._local_tokens.pop(key, None)
        self._local_last_update.pop(key, None)

        redis_client = await self._get_redis()
        if redis_client and not self._using_fallback:
            try:
                full_key = f"{self.config.key_prefix}{key}"
                await redis_client.delete(full_key)
            except Exception as e:
                logger.warning(f"Failed to reset Redis key: {e}")

    async def health_check(self) -> Dict[str, Any]:
        """Check health of rate limiter."""
        status = {
            "type": "distributed" if not self._using_fallback else "local_fallback",
            "redis_available": REDIS_AVAILABLE,
            "using_fallback": self._using_fallback,
        }

        if REDIS_AVAILABLE and self._redis:
            try:
                await asyncio.wait_for(self._redis.ping(), timeout=self.config.redis_timeout)
                status["redis_connected"] = True
            except Exception:
                status["redis_connected"] = False

        return status
