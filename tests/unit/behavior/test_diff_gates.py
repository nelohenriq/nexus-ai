"""Unit tests for Diff Quality Gates."""

import pytest
import time

from nexus.behavior.diff_gates import (
    DiffQualityGate,
    QualityCheck,
    ApprovalWorkflow,
    GateResult,
    GateStatus,
    CheckResult,
    CheckSeverity,
)


class TestCheckResult:
    """Tests for CheckResult."""

    def test_defaults(self):
        """Test default values."""
        result = CheckResult(check_name="test_check", passed=True)
        assert result.check_name == "test_check"
        assert result.passed is True
        assert result.severity == CheckSeverity.INFO

    def test_to_dict(self):
        """Test converting to dict."""
        result = CheckResult(
            check_name="test",
            passed=False,
            message="Failed",
            severity=CheckSeverity.ERROR,
        )
        data = result.to_dict()
        assert data["check_name"] == "test"
        assert data["passed"] is False
        assert data["severity"] == 2


class TestQualityCheck:
    """Tests for QualityCheck."""

    def test_defaults(self):
        """Test default values."""
        check = QualityCheck(name="test_check")
        assert check.name == "test_check"
        assert check.enabled is True
        assert check.required is False

    def test_to_dict(self):
        """Test converting to dict."""
        check = QualityCheck(
            name="test",
            description="A test check",
            severity=CheckSeverity.WARNING,
            required=True,
        )
        data = check.to_dict()
        assert data["name"] == "test"
        assert data["required"] is True

    def test_run_pass(self):
        """Test running check that passes."""

        def pass_check(ctx):
            return CheckResult(check_name="test", passed=True)

        check = QualityCheck(name="test", check_func=pass_check)
        result = check.run()
        assert result.passed is True

    def test_run_fail(self):
        """Test running check that fails."""

        def fail_check(ctx):
            return CheckResult(check_name="test", passed=False, message="Failed")

        check = QualityCheck(name="test", check_func=fail_check)
        result = check.run()
        assert result.passed is False

    def test_run_disabled(self):
        """Test running disabled check."""
        check = QualityCheck(name="test", enabled=False)
        result = check.run()
        assert result.passed is True
        assert "skipped" in result.message.lower()

    def test_run_exception(self):
        """Test running check that raises exception."""

        def error_check(ctx):
            raise ValueError("Error")

        check = QualityCheck(name="test", check_func=error_check)
        result = check.run()
        assert result.passed is False
        assert "error" in result.message.lower()


class TestGateResult:
    """Tests for GateResult."""

    def test_defaults(self):
        """Test default values."""
        result = GateResult(gate_id="gate_1")
        assert result.gate_id == "gate_1"
        assert result.status == GateStatus.PENDING
        assert len(result.check_results) == 0

    def test_to_dict(self):
        """Test converting to dict."""
        result = GateResult(
            gate_id="gate_1",
            status=GateStatus.PASSED,
            score=0.9,
        )
        data = result.to_dict()
        assert data["gate_id"] == "gate_1"
        assert data["status"] == "passed"
        assert data["score"] == 0.9

    def test_all_passed(self):
        """Test all_passed property."""
        result = GateResult(gate_id="gate_1")
        result.check_results = [
            CheckResult(check_name="a", passed=True),
            CheckResult(check_name="b", passed=True),
        ]
        assert result.all_passed is True

        result.check_results.append(CheckResult(check_name="c", passed=False))
        assert result.all_passed is False

    def test_summary(self):
        """Test summary property."""
        result = GateResult(gate_id="gate_1", score=0.75)
        result.check_results = [
            CheckResult(check_name="a", passed=True),
            CheckResult(check_name="b", passed=True),
            CheckResult(check_name="c", passed=False),
        ]
        summary = result.summary
        assert "2/3" in summary
        assert "0.75" in summary


class TestApprovalWorkflow:
    """Tests for ApprovalWorkflow."""

    def test_init(self):
        """Test initialization."""
        workflow = ApprovalWorkflow()
        assert workflow.auto_approve_threshold == 0.9
        assert workflow.require_approval_below == 0.7

    def test_request_approval(self):
        """Test requesting approval."""
        workflow = ApprovalWorkflow()
        gate_result = GateResult(gate_id="gate_1", score=0.5)

        request_id = workflow.request_approval("gate_1", gate_result)
        assert request_id == "approval_1"

    def test_approve(self):
        """Test approving request."""
        workflow = ApprovalWorkflow()
        gate_result = GateResult(gate_id="gate_1")
        request_id = workflow.request_approval("gate_1", gate_result)

        result = workflow.approve(request_id, "reviewer", "LGTM")
        assert result is True

        # Request should be moved to history
        pending = workflow.get_pending_approvals()
        assert len(pending) == 0

    def test_reject(self):
        """Test rejecting request."""
        workflow = ApprovalWorkflow()
        gate_result = GateResult(gate_id="gate_1")
        request_id = workflow.request_approval("gate_1", gate_result)

        result = workflow.reject(request_id, "reviewer", "Needs work")
        assert result is True

    def test_approve_nonexistent(self):
        """Test approving nonexistent request."""
        workflow = ApprovalWorkflow()
        result = workflow.approve("nonexistent", "reviewer")
        assert result is False

    def test_get_pending_approvals(self):
        """Test getting pending approvals."""
        workflow = ApprovalWorkflow()
        gate_result = GateResult(gate_id="gate_1")
        workflow.request_approval("gate_1", gate_result)

        pending = workflow.get_pending_approvals()
        assert len(pending) == 1

    def test_get_approval_history(self):
        """Test getting approval history."""
        workflow = ApprovalWorkflow()
        gate_result = GateResult(gate_id="gate_1")
        request_id = workflow.request_approval("gate_1", gate_result)
        workflow.approve(request_id, "reviewer")

        history = workflow.get_approval_history()
        assert len(history) == 1

    def test_should_auto_approve(self):
        """Test auto-approve check."""
        workflow = ApprovalWorkflow()
        assert workflow.should_auto_approve(0.95) is True
        assert workflow.should_auto_approve(0.85) is False

    def test_requires_approval(self):
        """Test requires approval check."""
        workflow = ApprovalWorkflow()
        assert workflow.requires_approval(0.5) is True
        assert workflow.requires_approval(0.8) is False


class TestDiffQualityGate:
    """Tests for DiffQualityGate."""

    def test_init(self):
        """Test initialization."""
        gate = DiffQualityGate()
        assert gate.name == "default"
        assert gate.auto_approve is True

    def test_add_check(self):
        """Test adding a check."""
        gate = DiffQualityGate()
        check = QualityCheck(name="test_check")
        gate.add_check(check)

        checks = gate.get_checks()
        assert len(checks) == 1

    def test_add_check_func(self):
        """Test adding check function."""
        gate = DiffQualityGate()

        def test_check(ctx):
            return CheckResult(check_name="test", passed=True)

        check = gate.add_check_func("test", test_check)
        assert check.name == "test"
        assert len(gate.get_checks()) == 1

    def test_remove_check(self):
        """Test removing a check."""
        gate = DiffQualityGate()
        gate.add_check(QualityCheck(name="test"))

        result = gate.remove_check("test")
        assert result is True
        assert len(gate.get_checks()) == 0

    def test_enable_disable_check(self):
        """Test enabling and disabling check."""
        gate = DiffQualityGate()
        gate.add_check(QualityCheck(name="test", enabled=True))

        gate.disable_check("test")
        checks = gate.get_checks()
        assert checks[0].enabled is False

        gate.enable_check("test")
        assert checks[0].enabled is True

    def test_evaluate_empty(self):
        """Test evaluating with no checks."""
        gate = DiffQualityGate()
        result = gate.evaluate()

        # With no checks, score is 0.0 which is below auto_approve threshold
        # So status is PENDING (awaiting approval)
        assert result.status in [GateStatus.PASSED, GateStatus.PENDING]
        assert result.score == 0.0

    def test_evaluate_all_pass(self):
        """Test evaluating with all checks passing."""
        gate = DiffQualityGate()

        def pass_check(ctx):
            return CheckResult(check_name="test", passed=True)

        gate.add_check_func("check1", pass_check)
        gate.add_check_func("check2", pass_check)

        result = gate.evaluate()
        assert result.status == GateStatus.PASSED
        assert result.score == 1.0

    def test_evaluate_some_fail(self):
        """Test evaluating with some checks failing."""
        gate = DiffQualityGate()

        def pass_check(ctx):
            return CheckResult(check_name="test", passed=True)

        def fail_check(ctx):
            return CheckResult(check_name="test", passed=False, severity=CheckSeverity.ERROR)

        gate.add_check_func("check1", pass_check)
        gate.add_check_func("check2", fail_check)

        result = gate.evaluate()
        assert result.status == GateStatus.FAILED
        assert result.has_errors is True

    def test_evaluate_warning_fail(self):
        """Test evaluating with warning failure."""
        gate = DiffQualityGate(fail_on_warning=True)

        def warn_check(ctx):
            return CheckResult(check_name="test", passed=False, severity=CheckSeverity.WARNING)

        gate.add_check_func("check1", warn_check)

        result = gate.evaluate()
        assert result.status == GateStatus.FAILED

    def test_approve_gate(self):
        """Test approving gate."""
        gate = DiffQualityGate()
        result = gate.evaluate()

        approved = gate.approve(result.gate_id, "reviewer")
        assert approved is True

        stored = gate.get_result(result.gate_id)
        assert stored.status == GateStatus.APPROVED

    def test_reject_gate(self):
        """Test rejecting gate."""
        gate = DiffQualityGate()
        result = gate.evaluate()

        rejected = gate.reject(result.gate_id, "reviewer", "Bad code")
        assert rejected is True

        stored = gate.get_result(result.gate_id)
        assert stored.status == GateStatus.REJECTED

    def test_get_result(self):
        """Test getting result."""
        gate = DiffQualityGate()
        result = gate.evaluate()

        stored = gate.get_result(result.gate_id)
        assert stored is not None
        assert stored.gate_id == result.gate_id

    def test_get_result_nonexistent(self):
        """Test getting nonexistent result."""
        gate = DiffQualityGate()
        result = gate.get_result("nonexistent")
        assert result is None

    def test_get_recent_results(self):
        """Test getting recent results."""
        gate = DiffQualityGate()
        gate.evaluate()
        gate.evaluate()
        gate.evaluate()

        results = gate.get_recent_results(limit=2)
        assert len(results) == 2

    def test_get_stats(self):
        """Test getting statistics."""
        gate = DiffQualityGate()
        gate.evaluate()
        gate.evaluate()

        stats = gate.get_stats()
        assert stats["gates_evaluated"] == 2
        assert stats["total_checks"] == 0

    def test_clear_history(self):
        """Test clearing history."""
        gate = DiffQualityGate()
        gate.evaluate()
        gate.evaluate()

        count = gate.clear_history()
        assert count == 2
        assert len(gate.get_recent_results()) == 0


class TestGateStatus:
    """Tests for GateStatus enum."""

    def test_values(self):
        """Test enum values."""
        assert GateStatus.PENDING.value == "pending"
        assert GateStatus.PASSED.value == "passed"
        assert GateStatus.FAILED.value == "failed"
        assert GateStatus.SKIPPED.value == "skipped"
        assert GateStatus.APPROVED.value == "approved"
        assert GateStatus.REJECTED.value == "rejected"


class TestCheckSeverity:
    """Tests for CheckSeverity enum."""

    def test_values(self):
        """Test enum values."""
        assert CheckSeverity.INFO.value == 0
        assert CheckSeverity.WARNING.value == 1
        assert CheckSeverity.ERROR.value == 2
        assert CheckSeverity.CRITICAL.value == 3

    def test_ordering(self):
        """Test severity ordering."""
        assert CheckSeverity.INFO.value < CheckSeverity.WARNING.value
        assert CheckSeverity.WARNING.value < CheckSeverity.ERROR.value
        assert CheckSeverity.ERROR.value < CheckSeverity.CRITICAL.value
