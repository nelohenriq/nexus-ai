"""Unit tests for Rate Limiter."""

import pytest
import asyncio

from nexus.efficiency.rate_limiter import RateLimiter, RateLimitConfig


@pytest.mark.asyncio
async def test_rate_limiter_acquire():
    """Test basic rate limiter acquire."""
    config = RateLimitConfig(max_rpm=10, window_ms=60000)
    limiter = RateLimiter(config)

    result = await limiter.acquire("test")
    assert result is True


@pytest.mark.asyncio
async def test_rate_limiter_exhausted():
    """Test rate limiter when exhausted."""
    config = RateLimitConfig(max_rpm=2, window_ms=60000)
    limiter = RateLimiter(config)

    await limiter.acquire("test")
    await limiter.acquire("test")

    result = await limiter.acquire("test")
    assert result is False


@pytest.mark.asyncio
async def test_rate_limiter_wait_for_slot():
    """Test waiting for rate limit slot."""
    config = RateLimitConfig(max_rpm=1, window_ms=100)
    limiter = RateLimiter(config)

    await limiter.acquire("test")

    result = await limiter.wait_for_slot("test", timeout=1.0)
    assert result is True


def test_rate_limiter_remaining():
    """Test getting remaining count."""
    config = RateLimitConfig(max_rpm=10)
    limiter = RateLimiter(config)

    remaining = limiter.get_remaining("test")
    assert remaining == 10


@pytest.mark.asyncio
async def test_rate_limiter_reset():
    """Test resetting rate limiter."""
    config = RateLimitConfig(max_rpm=2)
    limiter = RateLimiter(config)

    await limiter.acquire("test")
    await limiter.acquire("test")

    limiter.reset("test")

    result = await limiter.acquire("test")
    assert result is True
