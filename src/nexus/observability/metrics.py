"""Prometheus Metrics - Request counters, latency histograms, and custom metrics."""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import re

logger = logging.getLogger(__name__)


class MetricType(Enum):
    """Types of Prometheus metrics."""

    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


@dataclass
class Metric:
    """A Prometheus metric."""

    name: str
    metric_type: MetricType
    description: str
    labels: Dict[str, str] = field(default_factory=dict)
    value: float = 0.0
    buckets: List[float] = field(default_factory=list)
    bucket_values: Dict[float, int] = field(default_factory=dict)
    count: int = 0
    sum_: float = 0.0

    def __post_init__(self):
        if self.metric_type == MetricType.HISTOGRAM and not self.buckets:
            self.buckets = [
                0.005,
                0.01,
                0.025,
                0.05,
                0.075,
                0.1,
                0.25,
                0.5,
                0.75,
                1.0,
                2.5,
                5.0,
                7.5,
                10.0,
            ]
        for bucket in self.buckets:
            self.bucket_values[bucket] = 0


class MetricsRegistry:
    """Registry for Prometheus metrics."""

    def __init__(self, namespace: str = "nexus"):
        self._namespace = namespace
        self._metrics: Dict[str, Metric] = {}
        self._lock = threading.RLock()

    def _sanitize_name(self, name: str) -> str:
        """Sanitize metric name for Prometheus."""
        return re.sub(r"[^a-zA-Z0-9_]", "_", name)

    def counter(
        self,
        name: str,
        description: str = "",
        labels: Optional[Dict[str, str]] = None,
    ) -> Metric:
        """Create or get a counter metric."""
        full_name = f"{self._namespace}_{self._sanitize_name(name)}"

        with self._lock:
            if full_name not in self._metrics:
                self._metrics[full_name] = Metric(
                    name=full_name,
                    metric_type=MetricType.COUNTER,
                    description=description,
                    labels=labels or {},
                )
            return self._metrics[full_name]

    def gauge(
        self,
        name: str,
        description: str = "",
        labels: Optional[Dict[str, str]] = None,
    ) -> Metric:
        """Create or get a gauge metric."""
        full_name = f"{self._namespace}_{self._sanitize_name(name)}"

        with self._lock:
            if full_name not in self._metrics:
                self._metrics[full_name] = Metric(
                    name=full_name,
                    metric_type=MetricType.GAUGE,
                    description=description,
                    labels=labels or {},
                )
            return self._metrics[full_name]

    def histogram(
        self,
        name: str,
        description: str = "",
        buckets: Optional[List[float]] = None,
        labels: Optional[Dict[str, str]] = None,
    ) -> Metric:
        """Create or get a histogram metric."""
        full_name = f"{self._namespace}_{self._sanitize_name(name)}"

        with self._lock:
            if full_name not in self._metrics:
                self._metrics[full_name] = Metric(
                    name=full_name,
                    metric_type=MetricType.HISTOGRAM,
                    description=description,
                    buckets=buckets or [],
                    labels=labels or {},
                )
            return self._metrics[full_name]

    def inc(self, name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter."""
        metric = self.counter(name, labels=labels)
        with self._lock:
            metric.value += value
            metric.count += 1

    def dec(self, name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Decrement a gauge."""
        metric = self.gauge(name, labels=labels)
        with self._lock:
            metric.value -= value

    def set(self, name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge value."""
        metric = self.gauge(name, labels=labels)
        with self._lock:
            metric.value = value

    def observe(self, name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Observe a value for a histogram."""
        metric = self.histogram(name, labels=labels)

        with self._lock:
            metric.sum_ += value
            metric.count += 1

            for bucket in metric.buckets:
                if value <= bucket:
                    metric.bucket_values[bucket] += 1

    def get_metric(self, name: str) -> Optional[Metric]:
        """Get a metric by name."""
        full_name = f"{self._namespace}_{self._sanitize_name(name)}"
        return self._metrics.get(full_name)

    def get_all_metrics(self) -> Dict[str, Metric]:
        """Get all registered metrics."""
        with self._lock:
            return self._metrics.copy()

    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format."""
        lines = []

        with self._lock:
            for name, metric in sorted(self._metrics.items()):
                lines.append(f"# HELP {name} {metric.description}")
                lines.append(f"# TYPE {name} {metric.metric_type.value}")

                if metric.metric_type == MetricType.COUNTER:
                    lines.append(f"{name} {metric.value}")
                elif metric.metric_type == MetricType.GAUGE:
                    lines.append(f"{name} {metric.value}")
                elif metric.metric_type == MetricType.HISTOGRAM:
                    for bucket, count in sorted(metric.bucket_values.items()):
                        lines.append(f'{name}_bucket(le="{bucket}") {count}')
                    lines.append(f'{name}_bucket(le="+Inf") {metric.count}')
                    lines.append(f"{name}_sum {metric.sum_}")
                    lines.append(f"{name}_count {metric.count}")

        return "\n".join(lines)

    def clear(self) -> None:
        """Clear all metrics."""
        with self._lock:
            self._metrics.clear()


class MetricsCollector:
    """Collects metrics for agents and requests."""

    def __init__(self, registry: Optional[MetricsRegistry] = None):
        self._registry = registry or MetricsRegistry()
        self._request_times: Dict[str, float] = {}
        self._lock = threading.RLock()

    @property
    def registry(self) -> MetricsRegistry:
        """Get the metrics registry."""
        return self._registry

    def start_request(self, request_id: str, endpoint: str, method: str = "GET") -> None:
        """Start timing a request."""
        with self._lock:
            self._request_times[request_id] = time.time()
            self._registry.inc("requests_total", labels={"endpoint": endpoint, "method": method})

    def end_request(
        self,
        request_id: str,
        endpoint: str,
        method: str = "GET",
        status_code: int = 200,
    ) -> float:
        """End timing a request and record latency."""
        with self._lock:
            start_time = self._request_times.pop(request_id, None)

            if start_time is None:
                return 0.0

            latency = time.time() - start_time

            self._registry.observe(
                "request_latency_seconds",
                latency,
                labels={"endpoint": endpoint, "method": method},
            )

            if status_code >= 400:
                self._registry.inc(
                    "request_errors_total",
                    labels={"endpoint": endpoint, "method": method, "status": str(status_code)},
                )

            return latency

    def record_agent_message(self, agent_id: str, tokens_used: int = 0) -> None:
        """Record agent message metrics."""
        self._registry.inc("agent_messages_total", labels={"agent_id": agent_id})
        if tokens_used > 0:
            self._registry.inc(
                "agent_tokens_total", value=tokens_used, labels={"agent_id": agent_id}
            )

    def record_agent_error(self, agent_id: str, error_type: str) -> None:
        """Record agent error metrics."""
        self._registry.inc(
            "agent_errors_total",
            labels={"agent_id": agent_id, "error_type": error_type},
        )

    def set_agent_active(self, agent_id: str, active: bool) -> None:
        """Set agent active status."""
        self._registry.set(
            "agent_active",
            1.0 if active else 0.0,
            labels={"agent_id": agent_id},
        )

    def record_llm_call(self, provider: str, model: str, latency: float, tokens: int) -> None:
        """Record LLM call metrics."""
        self._registry.observe(
            "llm_call_latency_seconds",
            latency,
            labels={"provider": provider, "model": model},
        )
        self._registry.inc(
            "llm_tokens_total",
            value=tokens,
            labels={"provider": provider, "model": model},
        )

    def get_stats(self) -> Dict[str, Any]:
        """Get metrics statistics."""
        metrics = self._registry.get_all_metrics()

        stats = {
            "total_metrics": len(metrics),
            "metrics_by_type": defaultdict(int),
            "active_requests": len(self._request_times),
        }

        for metric in metrics.values():
            stats["metrics_by_type"][metric.metric_type.value] += 1

        return stats


def timed(name: str, registry: Optional[MetricsRegistry] = None):
    """Decorator to time a function and record as histogram."""
    _registry = registry or MetricsRegistry()

    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                latency = time.time() - start
                _registry.observe(name, latency)

        async def async_wrapper(*args, **kwargs):
            start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                latency = time.time() - start
                _registry.observe(name, latency)

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


_default_registry = MetricsRegistry()
_default_collector = MetricsCollector(_default_registry)


def get_default_registry() -> MetricsRegistry:
    """Get the default metrics registry."""
    return _default_registry


def get_default_collector() -> MetricsCollector:
    """Get the default metrics collector."""
    return _default_collector
