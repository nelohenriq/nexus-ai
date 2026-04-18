"""NEXUS Monitoring Package.

Note: This module re-exports from nexus.observability for backwards compatibility.
The canonical metrics implementation is in nexus.observability.metrics.
"""

from nexus.observability import (
    MetricsRegistry,
    MetricsCollector,
    Metric,
    MetricType,
    timed,
    get_default_registry,
    get_default_collector,
)
from nexus.monitoring.metrics import (
    Timer,
    get_collector,
    increment_counter,
    set_gauge,
    record_histogram,
    timer,
    log_event,
)

__all__ = [
    # From observability
    "MetricsRegistry",
    "MetricsCollector",
    "Metric",
    "MetricType",
    "timed",
    "get_default_registry",
    "get_default_collector",
    # From monitoring.metrics
    "Timer",
    "get_collector",
    "increment_counter",
    "set_gauge",
    "record_histogram",
    "timer",
    "log_event",
]
