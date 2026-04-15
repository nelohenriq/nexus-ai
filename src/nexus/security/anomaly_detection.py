"""Anomaly Detection - Detect unusual patterns."""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import time
import math


class AnomalyType(Enum):
    """Types of anomalies."""

    RATE_BURST = "rate_burst"
    UNUSUAL_VOLUME = "unusual_volume"
    PATTERN_DEVIATION = "pattern_deviation"
    ERROR_SPIKE = "error_spike"
    COST_SPIKE = "cost_spike"
    BEHAVIOR_CHANGE = "behavior_change"


@dataclass
class AnomalyEvent:
    """A detected anomaly."""

    anomaly_type: AnomalyType
    severity: float
    timestamp: float
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AnomalyConfig:
    """Configuration for anomaly detection."""

    history_size: int = 100
    rate_threshold_std: float = 3.0
    volume_threshold_std: float = 3.0
    error_rate_threshold: float = 0.3
    cost_threshold_std: float = 3.0
    min_samples: int = 10


class AnomalyDetector:
    """Detect anomalies in usage patterns."""

    def __init__(self, config: Optional[AnomalyConfig] = None):
        self.config = config or AnomalyConfig()
        self._request_times: List[float] = []
        self._request_sizes: List[int] = []
        self._errors: List[bool] = []
        self._costs: List[float] = []
        self._anomalies: List[AnomalyEvent] = []

    def record_request(
        self,
        size: int = 0,
        is_error: bool = False,
        cost: float = 0.0,
    ) -> Optional[AnomalyEvent]:
        """Record a request and check for anomalies."""
        now = time.time()

        self._request_times.append(now)
        self._request_sizes.append(size)
        self._errors.append(is_error)
        self._costs.append(cost)

        self._trim_history()

        if len(self._request_times) < self.config.min_samples:
            return None

        return self._check_anomalies(now, size, is_error, cost)

    def _trim_history(self) -> None:
        """Trim history to configured size."""
        while len(self._request_times) > self.config.history_size:
            self._request_times.pop(0)
            self._request_sizes.pop(0)
            self._errors.pop(0)
            self._costs.pop(0)

    def _check_anomalies(
        self,
        timestamp: float,
        size: int,
        is_error: bool,
        cost: float,
    ) -> Optional[AnomalyEvent]:
        """Check for anomalies in recent data."""
        anomaly = None

        rate_anomaly = self._check_rate_anomaly(timestamp)
        if rate_anomaly:
            anomaly = rate_anomaly
            self._anomalies.append(anomaly)

        volume_anomaly = self._check_volume_anomaly(size)
        if volume_anomaly:
            anomaly = volume_anomaly
            self._anomalies.append(anomaly)

        error_anomaly = self._check_error_anomaly(is_error)
        if error_anomaly:
            anomaly = error_anomaly
            self._anomalies.append(anomaly)

        cost_anomaly = self._check_cost_anomaly(cost)
        if cost_anomaly:
            anomaly = cost_anomaly
            self._anomalies.append(anomaly)

        return anomaly

    def _check_rate_anomaly(self, timestamp: float) -> Optional[AnomalyEvent]:
        """Check for rate anomalies."""
        if len(self._request_times) < self.config.min_samples:
            return None

        recent_times = self._request_times[-20:]
        if len(recent_times) < 2:
            return None

        intervals = [recent_times[i] - recent_times[i - 1] for i in range(1, len(recent_times))]
        if not intervals:
            return None

        mean_interval = sum(intervals) / len(intervals)
        variance = sum((x - mean_interval) ** 2 for x in intervals) / len(intervals)
        std_interval = math.sqrt(variance) if variance > 0 else 1.0

        current_interval = intervals[-1] if intervals else 0

        if std_interval > 0:
            z_score = abs(current_interval - mean_interval) / std_interval
            if z_score > self.config.rate_threshold_std:
                return AnomalyEvent(
                    anomaly_type=AnomalyType.RATE_BURST,
                    severity=min(1.0, z_score / 5.0),
                    timestamp=timestamp,
                    details={
                        "z_score": z_score,
                        "mean_interval": mean_interval,
                        "current_interval": current_interval,
                    },
                )

        return None

    def _check_volume_anomaly(self, size: int) -> Optional[AnomalyEvent]:
        """Check for volume anomalies."""
        if len(self._request_sizes) < self.config.min_samples:
            return None

        historical = self._request_sizes[:-1]
        if not historical:
            return None

        mean_size = sum(historical) / len(historical)
        variance = sum((x - mean_size) ** 2 for x in historical) / len(historical)
        std_size = math.sqrt(variance) if variance > 0 else 1.0

        if std_size > 0:
            z_score = abs(size - mean_size) / std_size
            if z_score > self.config.volume_threshold_std:
                return AnomalyEvent(
                    anomaly_type=AnomalyType.UNUSUAL_VOLUME,
                    severity=min(1.0, z_score / 5.0),
                    timestamp=time.time(),
                    details={
                        "z_score": z_score,
                        "mean_size": mean_size,
                        "current_size": size,
                    },
                )

        return None

    def _check_error_anomaly(self, is_error: bool) -> Optional[AnomalyEvent]:
        """Check for error rate anomalies."""
        if len(self._errors) < self.config.min_samples:
            return None

        recent_errors = self._errors[-20:]
        error_rate = sum(1 for e in recent_errors if e) / len(recent_errors)

        if error_rate > self.config.error_rate_threshold:
            return AnomalyEvent(
                anomaly_type=AnomalyType.ERROR_SPIKE,
                severity=min(1.0, error_rate),
                timestamp=time.time(),
                details={
                    "error_rate": error_rate,
                    "threshold": self.config.error_rate_threshold,
                },
            )

        return None

    def _check_cost_anomaly(self, cost: float) -> Optional[AnomalyEvent]:
        """Check for cost anomalies."""
        if len(self._costs) < self.config.min_samples:
            return None

        historical = [c for c in self._costs[:-1] if c > 0]
        if not historical:
            return None

        mean_cost = sum(historical) / len(historical)
        variance = sum((x - mean_cost) ** 2 for x in historical) / len(historical)
        std_cost = math.sqrt(variance) if variance > 0 else 0.01

        if std_cost > 0 and cost > 0:
            z_score = abs(cost - mean_cost) / std_cost
            if z_score > self.config.cost_threshold_std:
                return AnomalyEvent(
                    anomaly_type=AnomalyType.COST_SPIKE,
                    severity=min(1.0, z_score / 5.0),
                    timestamp=time.time(),
                    details={
                        "z_score": z_score,
                        "mean_cost": mean_cost,
                        "current_cost": cost,
                    },
                )

        return None

    def get_anomalies(
        self,
        anomaly_type: Optional[AnomalyType] = None,
        since: Optional[float] = None,
        limit: int = 100,
    ) -> List[AnomalyEvent]:
        """Get detected anomalies."""
        anomalies = self._anomalies.copy()

        if anomaly_type:
            anomalies = [a for a in anomalies if a.anomaly_type == anomaly_type]
        if since:
            anomalies = [a for a in anomalies if a.timestamp >= since]

        return anomalies[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get detection statistics."""
        return {
            "total_requests": len(self._request_times),
            "total_errors": sum(1 for e in self._errors if e),
            "total_cost": sum(self._costs),
            "anomalies_detected": len(self._anomalies),
            "anomaly_types": {
                t.value: len([a for a in self._anomalies if a.anomaly_type == t])
                for t in AnomalyType
            },
        }

    def reset(self) -> None:
        """Reset detector state."""
        self._request_times.clear()
        self._request_sizes.clear()
        self._errors.clear()
        self._costs.clear()
        self._anomalies.clear()
