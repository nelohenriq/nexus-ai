"""Unit tests for DistributedRateLimiter."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from nexus.efficiency.distributed_rate_limiter import (
    DistributedRateLimiter,
    DistributedRateLimitConfig,
    REDIS_AVAILABLE,
)


class TestDistributedRateLimiter:
    """Tests for DistributedRateLimiter class."""

    def test_config_defaults(self):
        """Test default configuration values."""
        config = DistributedRateLimitConfig()
        assert config.max_rpm == 60
        assert config.window_ms == 60000
        assert config.redis_url == "redis://localhost:6379"
        assert config.fallback_to_local is True

    @pytest.mark.asyncio
    async def test_local_fallback_acquire(self):
        """Test local fallback when Redis unavailable."""
        limiter = DistributedRateLimiter()

        for _ in range(10):
            result = await limiter.acquire("test")
            assert result is True

    @pytest.mark.asyncio
    async def test_local_fallback_rate_limit(self):
        """Test that local fallback respects rate limits."""
        config = DistributedRateLimitConfig(max_rpm=5)
        limiter = DistributedRateLimiter(config)

        for _ in range(5):
            result = await limiter.acquire("test")
            assert result is True

        result = await limiter.acquire("test")
        assert result is False

    @pytest.mark.asyncio
    async def test_wait_for_slot(self):
        """Test waiting for rate limit slot."""
        config = DistributedRateLimitConfig(max_rpm=1)
        limiter = DistributedRateLimiter(config)

        result = await limiter.acquire("test")
        assert result is True

        start = asyncio.get_event_loop().time()
        result = await limiter.wait_for_slot("test", timeout=0.1, poll_interval=0.05)
        elapsed = asyncio.get_event_loop().time() - start

        assert result is False
        assert elapsed >= 0.1

    @pytest.mark.asyncio
    async def test_reset(self):
        """Test resetting rate limit."""
        config = DistributedRateLimitConfig(max_rpm=1)
        limiter = DistributedRateLimiter(config)

        await limiter.acquire("test")
        result = await limiter.acquire("test")
        assert result is False

        await limiter.reset("test")

        result = await limiter.acquire("test")
        assert result is True

    @pytest.mark.asyncio
    async def test_is_using_fallback(self):
        """Test fallback detection."""
        limiter = DistributedRateLimiter()

        await limiter.acquire("test")
        assert limiter.is_using_fallback() is True

    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health check."""
        limiter = DistributedRateLimiter()

        health = await limiter.health_check()

        assert "type" in health
        assert "redis_available" in health
        assert "using_fallback" in health

    @pytest.mark.asyncio
    async def test_get_remaining_local(self):
        """Test getting remaining requests."""
        config = DistributedRateLimitConfig(max_rpm=10)
        limiter = DistributedRateLimiter(config)

        for _ in range(5):
            await limiter.acquire("test")

        remaining = limiter.get_remaining_local("test")
        assert 0 <= remaining <= 10

    @pytest.mark.asyncio
    async def test_multiple_keys(self):
        """Test rate limiting with multiple keys - each key has its own limit."""
        config = DistributedRateLimitConfig(max_rpm=2)
        limiter = DistributedRateLimiter(config)

        result1 = await limiter.acquire("key1")
        result2 = await limiter.acquire("key2")
        assert result1 is True
        assert result2 is True

        result1 = await limiter.acquire("key1")
        result2 = await limiter.acquire("key2")
        assert result1 is True
        assert result2 is True

        result1 = await limiter.acquire("key1")
        result2 = await limiter.acquire("key2")
        assert result1 is False
        assert result2 is False

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the limiter."""
        limiter = DistributedRateLimiter()

        await limiter.acquire("test")
        await limiter.close()

    @pytest.mark.skipif(not REDIS_AVAILABLE, reason="Redis not available")
    @pytest.mark.asyncio
    async def test_redis_connection_mock(self):
        """Test Redis connection with mock."""
        with patch("nexus.efficiency.distributed_rate_limiter.redis") as mock_redis:
            mock_client = AsyncMock()
            mock_client.ping = AsyncMock(return_value=True)
            mock_client.script_load = AsyncMock(return_value="script_sha")
            mock_redis.from_url.return_value = mock_client

            config = DistributedRateLimitConfig(max_rpm=10)
            limiter = DistributedRateLimiter(config)

            await limiter._get_redis()

            mock_redis.from_url.assert_called_once()
