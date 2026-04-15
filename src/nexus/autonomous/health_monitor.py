"""Health Monitor - Monitor system health with alerts and auto-recovery."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health status levels."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class AlertSeverity(Enum):
    """Alert severity levels."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class HealthCheck:
    """A health check definition."""

    name: str
    check_func: Callable[[], bool]
    interval_seconds: float = 30.0
    timeout_seconds: float = 10.0
    last_check: Optional[float] = None
    last_result: Optional[bool] = None
    consecutive_failures: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthAlert:
    """A health alert."""

    id: str
    check_name: str
    severity: AlertSeverity
    message: str
    timestamp: float
    resolved: bool = False
    resolved_at: Optional[float] = None


@dataclass
class ComponentHealth:
    """Health status of a component."""

    name: str
    status: HealthStatus
    last_heartbeat: float
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class HealthMonitor:
    """Monitor system health with heartbeat tracking and alerts."""

    def __init__(
        self,
        heartbeat_timeout: float = 60.0,
        check_interval: float = 30.0,
    ):
        self._heartbeat_timeout = heartbeat_timeout
        self._check_interval = check_interval
        self._checks: Dict[str, HealthCheck] = {}
        self._components: Dict[str, ComponentHealth] = {}
        self._alerts: List[HealthAlert] = []
        self._lock = threading.RLock()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._on_alert_callbacks: List[Callable] = []
        self._on_recovery_callbacks: List[Callable] = []
        self._alert_id_counter = 0
        self._stats = {
            "checks_run": 0,
            "alerts_raised": 0,
            "alerts_resolved": 0,
            "recoveries_triggered": 0,
        }

    def register_check(
        self,
        name: str,
        check_func: Callable[[], bool],
        interval_seconds: float = 30.0,
        timeout_seconds: float = 10.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> HealthCheck:
        """Register a health check."""
        with self._lock:
            check = HealthCheck(
                name=name,
                check_func=check_func,
                interval_seconds=interval_seconds,
                timeout_seconds=timeout_seconds,
                metadata=metadata or {},
            )
            self._checks[name] = check
            logger.info(f"Registered health check: {name}")
            return check

    def unregister_check(self, name: str) -> bool:
        """Unregister a health check."""
        with self._lock:
            if name in self._checks:
                del self._checks[name]
                return True
            return False

    def register_component(
        self,
        name: str,
        initial_status: HealthStatus = HealthStatus.UNKNOWN,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ComponentHealth:
        """Register a component for monitoring."""
        with self._lock:
            component = ComponentHealth(
                name=name,
                status=initial_status,
                last_heartbeat=time.time(),
                metadata=metadata or {},
            )
            self._components[name] = component
            logger.info(f"Registered component: {name}")
            return component

    def heartbeat(self, component_name: str) -> bool:
        """Record a heartbeat for a component."""
        with self._lock:
            if component_name not in self._components:
                return False

            self._components[component_name].last_heartbeat = time.time()
            self._components[component_name].status = HealthStatus.HEALTHY
            return True

    async def start(self) -> None:
        """Start the health monitor."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("Health monitor started")

    async def stop(self) -> None:
        """Stop the health monitor."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Health monitor stopped")

    async def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self._running:
            await self._run_checks()
            await self._check_timeouts()
            await asyncio.sleep(self._check_interval)

    async def _run_checks(self) -> None:
        """Run all due health checks."""
        now = time.time()

        for name, check in list(self._checks.items()):
            if check.last_check and now - check.last_check < check.interval_seconds:
                continue

            await self._run_check(name, check)

    async def _run_check(self, name: str, check: HealthCheck) -> None:
        """Run a single health check."""
        self._stats["checks_run"] += 1

        try:
            if asyncio.iscoroutinefunction(check.check_func):
                result = await asyncio.wait_for(
                    check.check_func(),
                    timeout=check.timeout_seconds,
                )
            else:
                loop = asyncio.get_event_loop()
                result = await asyncio.wait_for(
                    loop.run_in_executor(None, check.check_func),
                    timeout=check.timeout_seconds,
                )

            check.last_check = time.time()
            check.last_result = result

            if not result:
                check.consecutive_failures += 1
                if check.consecutive_failures >= 3:
                    await self._raise_alert(
                        name,
                        AlertSeverity.ERROR,
                        f"Check {name} failed {check.consecutive_failures} times",
                    )
            else:
                if check.consecutive_failures >= 3:
                    await self._resolve_alerts(name)
                check.consecutive_failures = 0

        except asyncio.TimeoutError:
            check.last_check = time.time()
            check.last_result = False
            check.consecutive_failures += 1
            await self._raise_alert(name, AlertSeverity.WARNING, f"Check {name} timed out")

        except Exception as e:
            check.last_check = time.time()
            check.last_result = False
            check.consecutive_failures += 1
            await self._raise_alert(name, AlertSeverity.ERROR, f"Check {name} error: {e}")

    async def _check_timeouts(self) -> None:
        """Check for component timeouts."""
        now = time.time()

        for name, component in list(self._components.items()):
            if now - component.last_heartbeat > self._heartbeat_timeout:
                if component.status != HealthStatus.UNHEALTHY:
                    component.status = HealthStatus.UNHEALTHY
                    await self._raise_alert(
                        name,
                        AlertSeverity.CRITICAL,
                        f"Component {name} heartbeat timeout",
                    )
                    await self._trigger_recovery(name)

    async def _raise_alert(self, check_name: str, severity: AlertSeverity, message: str) -> None:
        """Raise a health alert."""
        with self._lock:
            self._alert_id_counter += 1
            alert = HealthAlert(
                id=f"alert_{self._alert_id_counter}",
                check_name=check_name,
                severity=severity,
                message=message,
                timestamp=time.time(),
            )
            self._alerts.append(alert)
            self._stats["alerts_raised"] += 1

        logger.warning(f"Health alert [{severity.value}]: {message}")

        for callback in self._on_alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(alert)
                else:
                    callback(alert)
            except Exception as e:
                logger.error(f"Alert callback error: {e}")

    async def _resolve_alerts(self, check_name: str) -> None:
        """Resolve alerts for a check."""
        with self._lock:
            for alert in self._alerts:
                if alert.check_name == check_name and not alert.resolved:
                    alert.resolved = True
                    alert.resolved_at = time.time()
                    self._stats["alerts_resolved"] += 1

    async def _trigger_recovery(self, component_name: str) -> None:
        """Trigger recovery for a component."""
        self._stats["recoveries_triggered"] += 1
        logger.info(f"Triggering recovery for: {component_name}")

        for callback in self._on_recovery_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(component_name)
                else:
                    callback(component_name)
            except Exception as e:
                logger.error(f"Recovery callback error: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Get overall health status."""
        with self._lock:
            checks_status = {
                name: {
                    "last_result": check.last_result,
                    "consecutive_failures": check.consecutive_failures,
                }
                for name, check in self._checks.items()
            }

            components_status = {
                name: {
                    "status": comp.status.value,
                    "last_heartbeat": comp.last_heartbeat,
                }
                for name, comp in self._components.items()
            }

            overall = HealthStatus.HEALTHY
            for comp in self._components.values():
                if comp.status == HealthStatus.CRITICAL:
                    overall = HealthStatus.CRITICAL
                    break
                elif comp.status == HealthStatus.UNHEALTHY:
                    overall = HealthStatus.UNHEALTHY
                elif comp.status == HealthStatus.DEGRADED and overall != HealthStatus.UNHEALTHY:
                    overall = HealthStatus.DEGRADED

            return {
                "overall": overall.value,
                "checks": checks_status,
                "components": components_status,
                "stats": self._stats.copy(),
                "active_alerts": len([a for a in self._alerts if not a.resolved]),
            }

    def get_alerts(
        self,
        severity: Optional[AlertSeverity] = None,
        resolved: Optional[bool] = None,
        limit: int = 100,
    ) -> List[HealthAlert]:
        """Get alerts with optional filtering."""
        with self._lock:
            alerts = self._alerts.copy()

        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        if resolved is not None:
            alerts = [a for a in alerts if a.resolved == resolved]

        return alerts[-limit:]

    def on_alert(self, callback: Callable) -> None:
        """Add alert callback."""
        self._on_alert_callbacks.append(callback)

    def on_recovery(self, callback: Callable) -> None:
        """Add recovery callback."""
        self._on_recovery_callbacks.append(callback)

    async def run_check(self, name: str) -> Optional[bool]:
        """Manually run a specific check."""
        check = self._checks.get(name)
        if not check:
            return None
        await self._run_check(name, check)
        return check.last_result

    def update_component_status(
        self,
        name: str,
        status: HealthStatus,
        message: str = "",
    ) -> bool:
        """Update component status."""
        with self._lock:
            if name not in self._components:
                return False
            self._components[name].status = status
            self._components[name].message = message
            return True
