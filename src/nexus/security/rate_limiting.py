"""Security Rate Limiting - Rate limiting as a security layer."""

import time
from typing import Dict, Optional
from dataclasses import dataclass
from enum import Enum


class RateLimitAction(Enum):
    """Actions to take when rate limit is hit."""

    ALLOW = "allow"
    THROTTLE = "throttle"
    BLOCK = "block"


@dataclass
class SecurityRateLimitConfig:
    """Configuration for security rate limiting."""

    max_requests_per_minute: int = 60
    max_requests_per_hour: int = 1000
    max_failed_attempts: int = 5
    block_duration_seconds: int = 300
    action_on_limit: RateLimitAction = RateLimitAction.THROTTLE


class SecurityRateLimiter:
    """Rate limiting as a security layer."""

    def __init__(self, config: Optional[SecurityRateLimitConfig] = None):
        self.config = config or SecurityRateLimitConfig()
        self._request_counts: Dict[str, list] = {}
        self._failed_attempts: Dict[str, int] = {}
        self._blocked_until: Dict[str, float] = {}

    def _cleanup_old_requests(self, key: str) -> None:
        """Remove requests older than 1 hour."""
        if key not in self._request_counts:
            return

        cutoff = time.time() - 3600
        self._request_counts[key] = [t for t in self._request_counts[key] if t > cutoff]

    def check_rate_limit(self, key: str) -> tuple[bool, Optional[str]]:
        """Check if request is allowed under rate limit.

        Returns:
            Tuple of (allowed, reason_if_blocked)
        """
        now = time.time()

        if key in self._blocked_until:
            if now < self._blocked_until[key]:
                return False, "Blocked due to too many failed attempts"
            del self._blocked_until[key]

        self._cleanup_old_requests(key)

        requests = self._request_counts.get(key, [])
        recent_minute = [t for t in requests if t > now - 60]
        recent_hour = [t for t in requests if t > now - 3600]

        if len(recent_minute) >= self.config.max_requests_per_minute:
            return False, "Minute rate limit exceeded"

        if len(recent_hour) >= self.config.max_requests_per_hour:
            return False, "Hourly rate limit exceeded"

        return True, None

    def record_request(self, key: str, success: bool = True) -> None:
        """Record a request attempt."""
        now = time.time()

        if key not in self._request_counts:
            self._request_counts[key] = []
        self._request_counts[key].append(now)

        if not success:
            self._failed_attempts[key] = self._failed_attempts.get(key, 0) + 1

            if self._failed_attempts[key] >= self.config.max_failed_attempts:
                self._blocked_until[key] = now + self.config.block_duration_seconds
                self._failed_attempts[key] = 0
        else:
            self._failed_attempts[key] = 0

    def get_remaining(self, key: str) -> Dict[str, int]:
        """Get remaining requests for key."""
        self._cleanup_old_requests(key)

        requests = self._request_counts.get(key, [])
        now = time.time()

        recent_minute = len([t for t in requests if t > now - 60])
        recent_hour = len([t for t in requests if t > now - 3600])

        return {
            "minute": max(0, self.config.max_requests_per_minute - recent_minute),
            "hour": max(0, self.config.max_requests_per_hour - recent_hour),
        }

    def reset(self, key: str) -> None:
        """Reset rate limit for key."""
        self._request_counts.pop(key, None)
        self._failed_attempts.pop(key, None)
        self._blocked_until.pop(key, None)

    def is_blocked(self, key: str) -> bool:
        """Check if key is currently blocked."""
        if key not in self._blocked_until:
            return False
        return time.time() < self._blocked_until[key]
