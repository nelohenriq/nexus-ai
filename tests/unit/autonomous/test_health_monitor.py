"""Unit tests for Health Monitor."""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

from nexus.autonomous.health_monitor import (
    HealthMonitor,
    HealthStatus,
    HealthCheck,
    HealthAlert,
    ComponentHealth,
    AlertSeverity,
)


class TestHealthMonitor:
    """Tests for HealthMonitor."""

    def test_init(self):
        """Test initialization."""
        monitor = HealthMonitor(heartbeat_timeout=30.0, check_interval=15.0)
        assert monitor._heartbeat_timeout == 30.0
        assert monitor._check_interval == 15.0

    def test_register_check(self):
        """Test registering a health check."""
        monitor = HealthMonitor()
        check = monitor.register_check(
            name="test_check",
            check_func=lambda: True,
            interval_seconds=60.0,
            timeout_seconds=5.0,
        )

        assert check.name == "test_check"
        assert check.interval_seconds == 60.0
        assert check.timeout_seconds == 5.0
        assert "test_check" in monitor._checks

    def test_unregister_check(self):
        """Test unregistering a health check."""
        monitor = HealthMonitor()
        monitor.register_check("test_check", lambda: True)

        result = monitor.unregister_check("test_check")
        assert result is True
        assert "test_check" not in monitor._checks

        result = monitor.unregister_check("nonexistent")
        assert result is False

    def test_register_component(self):
        """Test registering a component."""
        monitor = HealthMonitor()
        component = monitor.register_component(
            name="api_server",
            initial_status=HealthStatus.HEALTHY,
            metadata={"port": 8080},
        )

        assert component.name == "api_server"
        assert component.status == HealthStatus.HEALTHY
        assert component.metadata["port"] == 8080
        assert "api_server" in monitor._components

    def test_heartbeat(self):
        """Test recording a heartbeat."""
        monitor = HealthMonitor()
        monitor.register_component("worker")

        result = monitor.heartbeat("worker")
        assert result is True

        component = monitor._components["worker"]
        assert component.status == HealthStatus.HEALTHY
        assert component.last_heartbeat > 0

    def test_heartbeat_unknown_component(self):
        """Test heartbeat for unknown component."""
        monitor = HealthMonitor()
        result = monitor.heartbeat("unknown")
        assert result is False

    def test_update_component_status(self):
        """Test updating component status."""
        monitor = HealthMonitor()
        monitor.register_component("service")

        result = monitor.update_component_status(
            "service",
            HealthStatus.DEGRADED,
            "High latency detected",
        )
        assert result is True

        component = monitor._components["service"]
        assert component.status == HealthStatus.DEGRADED
        assert component.message == "High latency detected"

    def test_get_status(self):
        """Test getting overall status."""
        monitor = HealthMonitor()
        monitor.register_component("comp1", HealthStatus.HEALTHY)
        monitor.register_component("comp2", HealthStatus.HEALTHY)

        status = monitor.get_status()

        assert status["overall"] == HealthStatus.HEALTHY.value
        assert "comp1" in status["components"]
        assert "comp2" in status["components"]

    def test_get_status_unhealthy(self):
        """Test status with unhealthy component."""
        monitor = HealthMonitor()
        monitor.register_component("comp1", HealthStatus.HEALTHY)
        monitor.register_component("comp2", HealthStatus.UNHEALTHY)

        status = monitor.get_status()
        assert status["overall"] == HealthStatus.UNHEALTHY.value

    def test_get_status_critical(self):
        """Test status with critical component."""
        monitor = HealthMonitor()
        monitor.register_component("comp1", HealthStatus.UNHEALTHY)
        monitor.register_component("comp2", HealthStatus.CRITICAL)

        status = monitor.get_status()
        assert status["overall"] == HealthStatus.CRITICAL.value

    def test_get_alerts(self):
        """Test getting alerts."""
        monitor = HealthMonitor()

        alert = HealthAlert(
            id="alert_1",
            check_name="test",
            severity=AlertSeverity.WARNING,
            message="Test alert",
            timestamp=time.time(),
        )
        monitor._alerts.append(alert)

        alerts = monitor.get_alerts()
        assert len(alerts) == 1
        assert alerts[0].check_name == "test"

    def test_get_alerts_filtered(self):
        """Test getting filtered alerts."""
        monitor = HealthMonitor()

        monitor._alerts.append(
            HealthAlert(
                id="alert_1",
                check_name="test",
                severity=AlertSeverity.WARNING,
                message="Warning",
                timestamp=time.time(),
            )
        )
        monitor._alerts.append(
            HealthAlert(
                id="alert_2",
                check_name="test",
                severity=AlertSeverity.ERROR,
                message="Error",
                timestamp=time.time(),
            )
        )

        alerts = monitor.get_alerts(severity=AlertSeverity.ERROR)
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ERROR

    def test_on_alert_callback(self):
        """Test alert callback registration."""
        monitor = HealthMonitor()
        callback = MagicMock()
        monitor.on_alert(callback)

        assert callback in monitor._on_alert_callbacks

    def test_on_recovery_callback(self):
        """Test recovery callback registration."""
        monitor = HealthMonitor()
        callback = MagicMock()
        monitor.on_recovery(callback)

        assert callback in monitor._on_recovery_callbacks

    @pytest.mark.asyncio
    async def test_run_check_success(self):
        """Test running a health check successfully."""
        monitor = HealthMonitor()
        monitor.register_check("test", lambda: True)

        result = await monitor.run_check("test")
        assert result is True

        check = monitor._checks["test"]
        assert check.last_result is True
        assert check.consecutive_failures == 0

    @pytest.mark.asyncio
    async def test_run_check_failure(self):
        """Test running a failing health check."""
        monitor = HealthMonitor()
        monitor.register_check("test", lambda: False)

        result = await monitor.run_check("test")
        assert result is False

        check = monitor._checks["test"]
        assert check.consecutive_failures == 1

    @pytest.mark.asyncio
    async def test_run_check_timeout(self):
        """Test health check timeout."""
        monitor = HealthMonitor()

        def slow_check():
            time.sleep(2)
            return True

        monitor.register_check("test", slow_check, timeout_seconds=0.5)

        result = await monitor.run_check("test")
        assert result is False

        alerts = monitor.get_alerts(severity=AlertSeverity.WARNING)
        assert len(alerts) >= 1
        assert "timed out" in alerts[0].message

    @pytest.mark.asyncio
    async def test_run_check_nonexistent(self):
        """Test running nonexistent check."""
        monitor = HealthMonitor()
        result = await monitor.run_check("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Test starting and stopping monitor."""
        monitor = HealthMonitor(check_interval=0.1)

        await monitor.start()
        assert monitor._running is True
        assert monitor._task is not None

        await monitor.stop()
        assert monitor._running is False

    @pytest.mark.asyncio
    async def test_double_start(self):
        """Test double start doesn't create duplicate tasks."""
        monitor = HealthMonitor()

        await monitor.start()
        task = monitor._task
        await monitor.start()

        assert monitor._task is task

        await monitor.stop()


class TestHealthStatus:
    """Tests for HealthStatus enum."""

    def test_values(self):
        """Test enum values."""
        assert HealthStatus.HEALTHY.value == "healthy"
        assert HealthStatus.DEGRADED.value == "degraded"
        assert HealthStatus.UNHEALTHY.value == "unhealthy"
        assert HealthStatus.CRITICAL.value == "critical"
        assert HealthStatus.UNKNOWN.value == "unknown"


class TestAlertSeverity:
    """Tests for AlertSeverity enum."""

    def test_values(self):
        """Test enum values."""
        assert AlertSeverity.INFO.value == "info"
        assert AlertSeverity.WARNING.value == "warning"
        assert AlertSeverity.ERROR.value == "error"
        assert AlertSeverity.CRITICAL.value == "critical"


class TestHealthCheck:
    """Tests for HealthCheck dataclass."""

    def test_defaults(self):
        """Test default values."""
        check = HealthCheck(name="test", check_func=lambda: True)

        assert check.name == "test"
        assert check.interval_seconds == 30.0
        assert check.timeout_seconds == 10.0
        assert check.last_check is None
        assert check.last_result is None
        assert check.consecutive_failures == 0
        assert check.metadata == {}


class TestComponentHealth:
    """Tests for ComponentHealth dataclass."""

    def test_defaults(self):
        """Test default values."""
        comp = ComponentHealth(
            name="test",
            status=HealthStatus.HEALTHY,
            last_heartbeat=time.time(),
        )

        assert comp.name == "test"
        assert comp.status == HealthStatus.HEALTHY
        assert comp.message == ""
        assert comp.metadata == {}
