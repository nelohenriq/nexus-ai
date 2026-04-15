"""Unit tests for Prometheus Metrics."""

import pytest
import time

from nexus.observability.metrics import (
    MetricsRegistry,
    MetricsCollector,
    Metric,
    MetricType,
    timed,
    get_default_registry,
    get_default_collector,
)


class TestMetricsRegistry:
    """Tests for MetricsRegistry."""

    def test_init(self):
        """Test initialization."""
        registry = MetricsRegistry()
        assert registry._namespace == "nexus"
        assert registry._metrics == {}

    def test_init_with_namespace(self):
        """Test initialization with custom namespace."""
        registry = MetricsRegistry(namespace="custom")
        assert registry._namespace == "custom"

    def test_counter(self):
        """Test creating a counter."""
        registry = MetricsRegistry()
        counter = registry.counter("requests_total", "Total requests")

        assert counter.name == "nexus_requests_total"
        assert counter.metric_type == MetricType.COUNTER
        assert counter.description == "Total requests"

    def test_gauge(self):
        """Test creating a gauge."""
        registry = MetricsRegistry()
        gauge = registry.gauge("active_connections", "Active connections")

        assert gauge.name == "nexus_active_connections"
        assert gauge.metric_type == MetricType.GAUGE

    def test_histogram(self):
        """Test creating a histogram."""
        registry = MetricsRegistry()
        hist = registry.histogram("latency_seconds", "Request latency")

        assert hist.name == "nexus_latency_seconds"
        assert hist.metric_type == MetricType.HISTOGRAM
        assert len(hist.buckets) > 0

    def test_inc(self):
        """Test incrementing a counter."""
        registry = MetricsRegistry()
        registry.inc("requests_total")

        metric = registry.get_metric("requests_total")
        assert metric is not None
        assert metric.value == 1.0

    def test_inc_with_value(self):
        """Test incrementing a counter with value."""
        registry = MetricsRegistry()
        registry.inc("requests_total", value=5)

        metric = registry.get_metric("requests_total")
        assert metric.value == 5.0

    def test_dec(self):
        """Test decrementing a gauge."""
        registry = MetricsRegistry()
        registry.set("connections", 10)
        registry.dec("connections")

        metric = registry.get_metric("connections")
        assert metric.value == 9.0

    def test_set(self):
        """Test setting a gauge value."""
        registry = MetricsRegistry()
        registry.set("connections", 42)

        metric = registry.get_metric("connections")
        assert metric.value == 42.0

    def test_observe(self):
        """Test observing a histogram value."""
        registry = MetricsRegistry()
        registry.observe("latency_seconds", 0.5)
        registry.observe("latency_seconds", 1.5)

        metric = registry.get_metric("latency_seconds")
        assert metric.count == 2
        assert metric.sum_ == 2.0

    def test_get_metric(self):
        """Test getting a metric."""
        registry = MetricsRegistry()
        registry.counter("test_metric")

        metric = registry.get_metric("test_metric")
        assert metric is not None

        metric = registry.get_metric("nonexistent")
        assert metric is None

    def test_get_all_metrics(self):
        """Test getting all metrics."""
        registry = MetricsRegistry()
        registry.counter("counter1")
        registry.gauge("gauge1")

        metrics = registry.get_all_metrics()
        assert len(metrics) == 2

    def test_export_prometheus(self):
        """Test exporting Prometheus format."""
        registry = MetricsRegistry()
        registry.inc("requests_total")
        registry.set("active_connections", 5)

        output = registry.export_prometheus()

        assert "nexus_requests_total" in output
        assert "nexus_active_connections" in output
        assert "# TYPE" in output
        assert "# HELP" in output

    def test_clear(self):
        """Test clearing metrics."""
        registry = MetricsRegistry()
        registry.counter("test")
        registry.clear()

        assert len(registry._metrics) == 0


class TestMetricsCollector:
    """Tests for MetricsCollector."""

    def test_init(self):
        """Test initialization."""
        collector = MetricsCollector()
        assert collector._registry is not None

    def test_init_with_registry(self):
        """Test initialization with custom registry."""
        registry = MetricsRegistry()
        collector = MetricsCollector(registry=registry)
        assert collector._registry == registry

    def test_start_request(self):
        """Test starting a request."""
        collector = MetricsCollector()
        collector.start_request("req1", "/api/test", "GET")

        assert "req1" in collector._request_times

        metric = collector._registry.get_metric("requests_total")
        assert metric is not None
        assert metric.value == 1.0

    def test_end_request(self):
        """Test ending a request."""
        collector = MetricsCollector()
        collector.start_request("req1", "/api/test", "GET")
        time.sleep(0.01)
        latency = collector.end_request("req1", "/api/test", "GET", 200)

        assert latency > 0
        assert "req1" not in collector._request_times

    def test_end_request_with_error(self):
        """Test ending a request with error."""
        collector = MetricsCollector()
        collector.start_request("req1", "/api/test", "GET")
        collector.end_request("req1", "/api/test", "GET", 500)

        error_metric = collector._registry.get_metric("request_errors_total")
        assert error_metric is not None

    def test_record_agent_message(self):
        """Test recording agent message."""
        collector = MetricsCollector()
        collector.record_agent_message("agent1", tokens_used=100)

        msg_metric = collector._registry.get_metric("agent_messages_total")
        token_metric = collector._registry.get_metric("agent_tokens_total")

        assert msg_metric is not None
        assert token_metric is not None
        assert token_metric.value == 100.0

    def test_record_agent_error(self):
        """Test recording agent error."""
        collector = MetricsCollector()
        collector.record_agent_error("agent1", "TimeoutError")

        metric = collector._registry.get_metric("agent_errors_total")
        assert metric is not None

    def test_set_agent_active(self):
        """Test setting agent active status."""
        collector = MetricsCollector()
        collector.set_agent_active("agent1", True)

        metric = collector._registry.get_metric("agent_active")
        assert metric.value == 1.0

    def test_record_llm_call(self):
        """Test recording LLM call."""
        collector = MetricsCollector()
        collector.record_llm_call("openai", "gpt-4", latency=1.5, tokens=500)

        latency_metric = collector._registry.get_metric("llm_call_latency_seconds")
        token_metric = collector._registry.get_metric("llm_tokens_total")

        assert latency_metric is not None
        assert token_metric is not None

    def test_get_stats(self):
        """Test getting statistics."""
        collector = MetricsCollector()
        collector.record_agent_message("agent1")

        stats = collector.get_stats()
        assert "total_metrics" in stats
        assert "metrics_by_type" in stats


class TestMetric:
    """Tests for Metric dataclass."""

    def test_defaults(self):
        """Test default values."""
        metric = Metric(name="test", metric_type=MetricType.COUNTER, description="Test")

        assert metric.name == "test"
        assert metric.value == 0.0
        assert metric.labels == {}

    def test_histogram_buckets(self):
        """Test histogram bucket initialization."""
        metric = Metric(
            name="test",
            metric_type=MetricType.HISTOGRAM,
            description="Test",
        )

        assert len(metric.buckets) > 0
        assert len(metric.bucket_values) == len(metric.buckets)


class TestMetricType:
    """Tests for MetricType enum."""

    def test_values(self):
        """Test enum values."""
        assert MetricType.COUNTER.value == "counter"
        assert MetricType.GAUGE.value == "gauge"
        assert MetricType.HISTOGRAM.value == "histogram"
        assert MetricType.SUMMARY.value == "summary"


class TestTimedDecorator:
    """Tests for timed decorator."""

    def test_timed_sync(self):
        """Test timed decorator with sync function."""
        registry = MetricsRegistry()

        @timed("test_function", registry=registry)
        def slow_function():
            time.sleep(0.01)
            return "done"

        result = slow_function()

        assert result == "done"
        metric = registry.get_metric("test_function")
        assert metric is not None
        assert metric.count >= 1

    @pytest.mark.asyncio
    async def test_timed_async(self):
        """Test timed decorator with async function."""
        registry = MetricsRegistry()

        @timed("async_function", registry=registry)
        async def async_function():
            await asyncio.sleep(0.01)
            return "done"

        import asyncio

        result = await async_function()

        assert result == "done"
        metric = registry.get_metric("async_function")
        assert metric is not None


class TestDefaultInstances:
    """Tests for default instances."""

    def test_get_default_registry(self):
        """Test getting default registry."""
        registry = get_default_registry()
        assert registry is not None
        assert isinstance(registry, MetricsRegistry)

    def test_get_default_collector(self):
        """Test getting default collector."""
        collector = get_default_collector()
        assert collector is not None
        assert isinstance(collector, MetricsCollector)
