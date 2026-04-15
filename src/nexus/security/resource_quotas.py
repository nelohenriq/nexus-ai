"""Resource Quotas - Limit resource usage."""

from typing import Dict, Optional
from dataclasses import dataclass, field
from enum import Enum
import time


class ResourceType(Enum):
    """Types of resources to quota."""

    TOKENS = "tokens"
    REQUESTS = "requests"
    COST = "cost"
    MEMORY = "memory"
    TIME = "time"
    CONCURRENT = "concurrent"


@dataclass
class QuotaLimit:
    """A quota limit."""

    resource_type: ResourceType
    max_value: float
    window_seconds: float = 3600.0


@dataclass
class ResourceQuotasConfig:
    """Configuration for resource quotas."""

    limits: Dict[ResourceType, QuotaLimit] = field(
        default_factory=lambda: {
            ResourceType.TOKENS: QuotaLimit(ResourceType.TOKENS, 100000, 3600),
            ResourceType.REQUESTS: QuotaLimit(ResourceType.REQUESTS, 1000, 3600),
            ResourceType.COST: QuotaLimit(ResourceType.COST, 10.0, 3600),
        }
    )
    default_action: str = "block"


class ResourceQuotas:
    """Manage resource quotas."""

    def __init__(self, config: Optional[ResourceQuotasConfig] = None):
        self.config = config or ResourceQuotasConfig()
        self._usage: Dict[str, Dict[ResourceType, list]] = {}
        self._current_concurrent: Dict[str, int] = {}

    def _cleanup_old_usage(self, key: str, resource_type: ResourceType) -> None:
        """Remove usage entries outside the window."""
        if key not in self._usage:
            return
        if resource_type not in self._usage[key]:
            return

        limit = self.config.limits.get(resource_type)
        if not limit:
            return

        cutoff = time.time() - limit.window_seconds
        self._usage[key][resource_type] = [
            (t, v) for t, v in self._usage[key][resource_type] if t > cutoff
        ]

    def check_quota(
        self,
        key: str,
        resource_type: ResourceType,
        amount: float = 1,
    ) -> tuple[bool, Optional[str]]:
        """Check if resource use is within quota.

        Returns:
            Tuple of (allowed, reason_if_denied)
        """
        if resource_type == ResourceType.CONCURRENT:
            current = self._current_concurrent.get(key, 0)
            limit = self.config.limits.get(resource_type)
            if limit and current >= limit.max_value:
                return False, f"Concurrent limit ({limit.max_value}) exceeded"
            return True, None

        self._cleanup_old_usage(key, resource_type)

        if key not in self._usage:
            self._usage[key] = {}
        if resource_type not in self._usage[key]:
            self._usage[key][resource_type] = []

        limit = self.config.limits.get(resource_type)
        if not limit:
            return True, None

        current_usage = sum(v for _, v in self._usage[key][resource_type])

        if current_usage + amount > limit.max_value:
            return False, f"{resource_type.value} quota ({limit.max_value}) exceeded"

        return True, None

    def record_usage(
        self,
        key: str,
        resource_type: ResourceType,
        amount: float = 1,
    ) -> None:
        """Record resource usage."""
        now = time.time()

        if key not in self._usage:
            self._usage[key] = {}
        if resource_type not in self._usage[key]:
            self._usage[key][resource_type] = []

        self._usage[key][resource_type].append((now, amount))

    def acquire_concurrent(self, key: str) -> bool:
        """Acquire a concurrent slot."""
        limit = self.config.limits.get(ResourceType.CONCURRENT)
        if not limit:
            return True

        current = self._current_concurrent.get(key, 0)
        if current >= limit.max_value:
            return False

        self._current_concurrent[key] = current + 1
        return True

    def release_concurrent(self, key: str) -> None:
        """Release a concurrent slot."""
        current = self._current_concurrent.get(key, 0)
        if current > 0:
            self._current_concurrent[key] = current - 1

    def get_usage(self, key: str) -> Dict[str, float]:
        """Get current usage for a key."""
        usage: Dict[str, float] = {}

        for resource_type in ResourceType:
            self._cleanup_old_usage(key, resource_type)

            if key in self._usage and resource_type in self._usage[key]:
                usage[resource_type.value] = sum(v for _, v in self._usage[key][resource_type])

        if key in self._current_concurrent:
            usage["concurrent"] = self._current_concurrent[key]

        return usage

    def get_remaining(self, key: str) -> Dict[str, float]:
        """Get remaining quota for a key."""
        remaining: Dict[str, float] = {}

        for resource_type, limit in self.config.limits.items():
            self._cleanup_old_usage(key, resource_type)

            current = 0.0
            if key in self._usage and resource_type in self._usage[key]:
                current = sum(v for _, v in self._usage[key][resource_type])

            remaining[resource_type.value] = max(0, limit.max_value - current)

        return remaining

    def reset(self, key: str) -> None:
        """Reset usage for a key."""
        self._usage.pop(key, None)
        self._current_concurrent.pop(key, None)
