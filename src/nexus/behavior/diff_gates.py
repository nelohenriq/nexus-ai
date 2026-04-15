"""Diff Quality Gates - Change verification and approval workflow.

This module provides:
- Change verification
- Quality checks
- Approval workflow
- Rejection handling
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class GateStatus(Enum):
    """Status of a quality gate."""

    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    APPROVED = "approved"
    REJECTED = "rejected"


class CheckSeverity(Enum):
    """Severity of a check."""

    INFO = 0
    WARNING = 1
    ERROR = 2
    CRITICAL = 3


@dataclass(slots=True)
class CheckResult:
    """Result of a quality check."""

    check_name: str
    passed: bool
    message: str = ""
    severity: CheckSeverity = CheckSeverity.INFO
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "message": self.message,
            "severity": self.severity.value,
            "details": self.details,
            "timestamp": self.timestamp,
        }


@dataclass(slots=True)
class QualityCheck:
    """A quality check to run on changes."""

    name: str
    description: str = ""
    check_func: Optional[Callable[[Any], CheckResult]] = None
    severity: CheckSeverity = CheckSeverity.WARNING
    enabled: bool = True
    required: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "severity": self.severity.value,
            "enabled": self.enabled,
            "required": self.required,
            "metadata": self.metadata,
        }

    def run(self, context: Optional[Any] = None) -> CheckResult:
        """Run the quality check.

        Args:
            context: Optional context for the check

        Returns:
            Check result
        """
        if not self.enabled:
            return CheckResult(
                check_name=self.name,
                passed=True,
                message="Check skipped",
                severity=CheckSeverity.INFO,
            )

        if self.check_func is None:
            return CheckResult(
                check_name=self.name,
                passed=True,
                message="No check function defined",
                severity=CheckSeverity.INFO,
            )

        try:
            return self.check_func(context)
        except Exception as e:
            return CheckResult(
                check_name=self.name,
                passed=False,
                message=f"Check failed with error: {e}",
                severity=self.severity,
            )


@dataclass(slots=True)
class GateResult:
    """Result of a quality gate evaluation."""

    gate_id: str
    status: GateStatus = GateStatus.PENDING
    check_results: List[CheckResult] = field(default_factory=list)
    score: float = 0.0
    passed_required: bool = True
    has_errors: bool = False
    has_warnings: bool = False
    approver: Optional[str] = None
    approved_at: Optional[float] = None
    rejection_reason: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "gate_id": self.gate_id,
            "status": self.status.value,
            "check_results": [r.to_dict() for r in self.check_results],
            "score": self.score,
            "passed_required": self.passed_required,
            "has_errors": self.has_errors,
            "has_warnings": self.has_warnings,
            "approver": self.approver,
            "approved_at": self.approved_at,
            "rejection_reason": self.rejection_reason,
            "timestamp": self.timestamp,
        }

    @property
    def all_passed(self) -> bool:
        """Check if all checks passed."""
        return all(r.passed for r in self.check_results)

    @property
    def summary(self) -> str:
        """Get result summary."""
        passed = sum(1 for r in self.check_results if r.passed)
        total = len(self.check_results)
        return f"{passed}/{total} checks passed (score: {self.score:.2f})"


@dataclass
class ApprovalWorkflow:
    """Workflow for approving changes.

    Features:
    - Approval request tracking
    - Multi-level approvals
    - Rejection handling
    """

    auto_approve_threshold: float = 0.9  # Auto-approve if score >= threshold
    require_approval_below: float = 0.7  # Require approval if score < threshold

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _pending_approvals: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    _approval_history: List[Dict[str, Any]] = field(default_factory=list)
    _approvers: Dict[str, List[str]] = field(default_factory=dict)  # gate_id -> approvers
    _approval_counter: int = 0

    def request_approval(
        self,
        gate_id: str,
        gate_result: GateResult,
        requested_by: str = "system",
        reason: str = "",
    ) -> str:
        """Request approval for a gate.

        Args:
            gate_id: Gate identifier
            gate_result: Gate evaluation result
            requested_by: Who requested approval
            reason: Reason for approval request

        Returns:
            Approval request ID
        """
        with self._lock:
            self._approval_counter += 1
            request_id = f"approval_{self._approval_counter}"

            self._pending_approvals[request_id] = {
                "gate_id": gate_id,
                "gate_result": gate_result.to_dict(),
                "requested_by": requested_by,
                "reason": reason,
                "requested_at": time.time(),
                "status": "pending",
            }

            logger.info(f"Approval requested for gate {gate_id}")
            return request_id

    def approve(
        self,
        request_id: str,
        approver: str,
        comment: str = "",
    ) -> bool:
        """Approve a pending request.

        Args:
            request_id: Approval request ID
            approver: Who approved
            comment: Optional comment

        Returns:
            True if approved successfully
        """
        with self._lock:
            if request_id not in self._pending_approvals:
                return False

            request = self._pending_approvals[request_id]
            request["status"] = "approved"
            request["approver"] = approver
            request["approved_at"] = time.time()
            request["comment"] = comment

            # Move to history
            self._approval_history.append(request)
            del self._pending_approvals[request_id]

            logger.info(f"Request {request_id} approved by {approver}")
            return True

    def reject(
        self,
        request_id: str,
        rejecter: str,
        reason: str,
    ) -> bool:
        """Reject a pending request.

        Args:
            request_id: Approval request ID
            rejecter: Who rejected
            reason: Rejection reason

        Returns:
            True if rejected successfully
        """
        with self._lock:
            if request_id not in self._pending_approvals:
                return False

            request = self._pending_approvals[request_id]
            request["status"] = "rejected"
            request["rejecter"] = rejecter
            request["rejected_at"] = time.time()
            request["rejection_reason"] = reason

            # Move to history
            self._approval_history.append(request)
            del self._pending_approvals[request_id]

            logger.info(f"Request {request_id} rejected by {rejecter}: {reason}")
            return True

    def get_pending_approvals(self) -> List[Dict[str, Any]]:
        """Get all pending approval requests.

        Returns:
            List of pending requests
        """
        with self._lock:
            return list(self._pending_approvals.values())

    def get_approval_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get approval history.

        Args:
            limit: Maximum entries to return

        Returns:
            List of historical approvals
        """
        with self._lock:
            return self._approval_history[-limit:]

    def should_auto_approve(self, score: float) -> bool:
        """Check if score qualifies for auto-approval.

        Args:
            score: Quality score

        Returns:
            True if should auto-approve
        """
        return score >= self.auto_approve_threshold

    def requires_approval(self, score: float) -> bool:
        """Check if score requires approval.

        Args:
            score: Quality score

        Returns:
            True if approval required
        """
        return score < self.require_approval_below


@dataclass
class DiffQualityGate:
    """Quality gate for change verification.

    Features:
    - Change verification
    - Quality checks
    - Approval workflow
    - Rejection handling
    """

    name: str = "default"
    auto_approve: bool = True
    fail_on_error: bool = True
    fail_on_warning: bool = False

    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)
    _checks: Dict[str, QualityCheck] = field(default_factory=dict)
    _workflow: ApprovalWorkflow = field(default_factory=ApprovalWorkflow)
    _gate_counter: int = 0
    _results_history: List[GateResult] = field(default_factory=list)
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "gates_evaluated": 0,
            "gates_passed": 0,
            "gates_failed": 0,
            "gates_approved": 0,
            "gates_rejected": 0,
        }
    )

    def add_check(
        self,
        check: QualityCheck,
    ) -> None:
        """Add a quality check.

        Args:
            check: Check to add
        """
        with self._lock:
            self._checks[check.name] = check

    def add_check_func(
        self,
        name: str,
        check_func: Callable[[Any], CheckResult],
        description: str = "",
        severity: CheckSeverity = CheckSeverity.WARNING,
        required: bool = False,
    ) -> QualityCheck:
        """Add a check function.

        Args:
            name: Check name
            check_func: Check function
            description: Check description
            severity: Check severity
            required: Whether check is required

        Returns:
            Created check
        """
        check = QualityCheck(
            name=name,
            description=description,
            check_func=check_func,
            severity=severity,
            required=required,
        )
        self.add_check(check)
        return check

    def remove_check(self, name: str) -> bool:
        """Remove a quality check.

        Args:
            name: Check name

        Returns:
            True if check was removed
        """
        with self._lock:
            if name in self._checks:
                del self._checks[name]
                return True
            return False

    def enable_check(self, name: str) -> bool:
        """Enable a check.

        Args:
            name: Check name

        Returns:
            True if check was enabled
        """
        with self._lock:
            if name in self._checks:
                self._checks[name].enabled = True
                return True
            return False

    def disable_check(self, name: str) -> bool:
        """Disable a check.

        Args:
            name: Check name

        Returns:
            True if check was disabled
        """
        with self._lock:
            if name in self._checks:
                self._checks[name].enabled = False
                return True
            return False

    def evaluate(
        self,
        context: Optional[Any] = None,
    ) -> GateResult:
        """Evaluate the quality gate.

        Args:
            context: Optional context for checks

        Returns:
            Gate result
        """
        with self._lock:
            self._gate_counter += 1
            gate_id = f"gate_{self._gate_counter}"
            self._stats["gates_evaluated"] += 1

        result = GateResult(gate_id=gate_id)

        # Run all checks
        for check in self._checks.values():
            check_result = check.run(context)
            result.check_results.append(check_result)

            # Track issues
            if not check_result.passed:
                if check_result.severity == CheckSeverity.ERROR:
                    result.has_errors = True
                elif check_result.severity == CheckSeverity.WARNING:
                    result.has_warnings = True

        # Calculate score
        if result.check_results:
            passed = sum(1 for r in result.check_results if r.passed)
            result.score = passed / len(result.check_results)

        # Check if required checks passed
        required_results = [
            r for c, r in zip(self._checks.values(), result.check_results) if c.required
        ]
        result.passed_required = all(r.passed for r in required_results)

        # Determine status
        if result.has_errors and self.fail_on_error:
            result.status = GateStatus.FAILED
            with self._lock:
                self._stats["gates_failed"] += 1
        elif result.has_warnings and self.fail_on_warning:
            result.status = GateStatus.FAILED
            with self._lock:
                self._stats["gates_failed"] += 1
        elif not result.passed_required:
            result.status = GateStatus.FAILED
            with self._lock:
                self._stats["gates_failed"] += 1
        elif self._workflow.should_auto_approve(result.score):
            result.status = GateStatus.PASSED
            with self._lock:
                self._stats["gates_passed"] += 1
        else:
            result.status = GateStatus.PENDING

        # Store result
        with self._lock:
            self._results_history.append(result)

        return result

    def approve(
        self,
        gate_id: str,
        approver: str,
        comment: str = "",
    ) -> bool:
        """Approve a gate result.

        Args:
            gate_id: Gate identifier
            approver: Who approved
            comment: Optional comment

        Returns:
            True if approved
        """
        with self._lock:
            for result in self._results_history:
                if result.gate_id == gate_id:
                    result.status = GateStatus.APPROVED
                    result.approver = approver
                    result.approved_at = time.time()
                    self._stats["gates_approved"] += 1
                    return True
            return False

    def reject(
        self,
        gate_id: str,
        rejecter: str,
        reason: str,
    ) -> bool:
        """Reject a gate result.

        Args:
            gate_id: Gate identifier
            rejecter: Who rejected
            reason: Rejection reason

        Returns:
            True if rejected
        """
        with self._lock:
            for result in self._results_history:
                if result.gate_id == gate_id:
                    result.status = GateStatus.REJECTED
                    result.rejection_reason = reason
                    self._stats["gates_rejected"] += 1
                    return True
            return False

    def get_result(self, gate_id: str) -> Optional[GateResult]:
        """Get a gate result by ID.

        Args:
            gate_id: Gate identifier

        Returns:
            Gate result or None
        """
        with self._lock:
            for result in self._results_history:
                if result.gate_id == gate_id:
                    return result
            return None

    def get_recent_results(self, limit: int = 10) -> List[GateResult]:
        """Get recent gate results.

        Args:
            limit: Maximum results to return

        Returns:
            List of recent results
        """
        with self._lock:
            return self._results_history[-limit:]

    def get_checks(self) -> List[QualityCheck]:
        """Get all checks.

        Returns:
            List of checks
        """
        with self._lock:
            return list(self._checks.values())

    def get_stats(self) -> Dict[str, Any]:
        """Get gate statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "total_checks": len(self._checks),
                "results_count": len(self._results_history),
            }

    def clear_history(self) -> int:
        """Clear results history.

        Returns:
            Number of results cleared
        """
        with self._lock:
            count = len(self._results_history)
            self._results_history.clear()
            return count
