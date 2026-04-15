"""Audit Logging - Security event tracking."""

import logging
import time
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from enum import Enum
import json


class AuditEventType(Enum):
    """Types of audit events."""

    AUTH_SUCCESS = "auth_success"
    AUTH_FAILURE = "auth_failure"
    PERMISSION_GRANTED = "permission_granted"
    PERMISSION_DENIED = "permission_denied"
    RATE_LIMIT_HIT = "rate_limit_hit"
    BUDGET_EXCEEDED = "budget_exceeded"
    INPUT_BLOCKED = "input_blocked"
    OUTPUT_FILTERED = "output_filtered"
    TOOL_EXECUTED = "tool_executed"
    TOOL_BLOCKED = "tool_blocked"
    MODEL_CALL = "model_call"
    DATA_ACCESS = "data_access"
    ANOMALY_DETECTED = "anomaly_detected"
    ENCRYPTION_KEY_ROTATION = "encryption_key_rotation"


@dataclass
class AuditEvent:
    """An audit event."""

    event_type: AuditEventType
    timestamp: float = field(default_factory=time.time)
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    resource: Optional[str] = None
    action: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: Optional[str] = None
    success: bool = True


class AuditLogger:
    """Log security-related events for auditing."""

    def __init__(self, name: str = "nexus.audit"):
        self._logger = logging.getLogger(name)
        self._handlers: list = []
        self._buffer: list[AuditEvent] = []
        self._buffer_size: int = 1000

    def log(self, event: AuditEvent) -> None:
        """Log an audit event."""
        self._buffer.append(event)
        if len(self._buffer) > self._buffer_size:
            self._flush_buffer()

        log_data = {
            "event_type": event.event_type.value,
            "timestamp": event.timestamp,
            "user_id": event.user_id,
            "session_id": event.session_id,
            "resource": event.resource,
            "action": event.action,
            "success": event.success,
            "details": event.details,
        }
        self._logger.info(json.dumps(log_data))

    def log_event(
        self,
        event_type: AuditEventType,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        resource: Optional[str] = None,
        action: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        success: bool = True,
    ) -> None:
        """Convenience method to log an event."""
        event = AuditEvent(
            event_type=event_type,
            user_id=user_id,
            session_id=session_id,
            resource=resource,
            action=action,
            details=details or {},
            success=success,
        )
        self.log(event)

    def _flush_buffer(self) -> None:
        """Flush buffer to persistent storage."""
        self._buffer = self._buffer[-self._buffer_size // 2 :]

    def get_events(
        self,
        event_type: Optional[AuditEventType] = None,
        user_id: Optional[str] = None,
        since: Optional[float] = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit events."""
        events = self._buffer.copy()

        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if user_id:
            events = [e for e in events if e.user_id == user_id]
        if since:
            events = [e for e in events if e.timestamp >= since]

        return events[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get audit statistics."""
        total = len(self._buffer)
        by_type: Dict[str, int] = {}
        failures = 0

        for event in self._buffer:
            key = event.event_type.value
            by_type[key] = by_type.get(key, 0) + 1
            if not event.success:
                failures += 1

        return {
            "total_events": total,
            "by_type": by_type,
            "failures": failures,
            "failure_rate": failures / total if total > 0 else 0,
        }
