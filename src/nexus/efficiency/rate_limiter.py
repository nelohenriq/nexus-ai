"""Rate Limiter - Token bucket implementation."""

import asyncio
import time
from typing import Optional, Dict
from dataclasses import dataclass


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    max_rpm: int = 60
    window_ms: int = 60000
    burst_allowance: float = 1.2


class RateLimiter:
    """Token bucket rate limiter with sliding window."""

    def __init__(self, config: Optional[RateLimitConfig] = None):
        self.config = config or RateLimitConfig()
        self._tokens: Dict[str, float] = {}
        self._last_update: Dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._retry_after: Dict[str, float] = {}

    async def acquire(self, key: str = "default") -> bool:
        """Acquire a rate limit slot."""
        async with self._lock:
            now = time.time() * 1000

            if key in self._retry_after:
                if now < self._retry_after[key]:
                    return False
                del self._retry_after[key]

            if key not in self._last_update:
                self._tokens[key] = self.config.max_rpm - 1
                self._last_update[key] = now
                return True

            tokens = self._tokens.get(key, self.config.max_rpm)
            last_update = self._last_update.get(key, now)

            elapsed = now - last_update
            refill = elapsed / self.config.window_ms * self.config.max_rpm
            tokens = min(self.config.max_rpm, tokens + refill)

            if tokens < 1:
                wait_time = (1 - tokens) / self.config.max_rpm * self.config.window_ms
                self._retry_after[key] = now + wait_time
                return False

            tokens -= 1
            self._tokens[key] = tokens
            self._last_update[key] = now

            return True

    async def wait_for_slot(self, key: str = "default", timeout: float = 30.0) -> bool:
        """Wait for a rate limit slot."""
        start = time.time()
        while True:
            if await self.acquire(key):
                return True
            if time.time() - start > timeout:
                return False
            await asyncio.sleep(0.1)

    def get_remaining(self, key: str = "default") -> int:
        """Get remaining requests for key."""
        return int(self._tokens.get(key, self.config.max_rpm))

    def reset(self, key: str = "default") -> None:
        """Reset rate limit for key."""
        self._tokens.pop(key, None)
        self._last_update.pop(key, None)
        self._retry_after.pop(key, None)
