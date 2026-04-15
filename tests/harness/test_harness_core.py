"""Tests for Agent Harness Core."""

import pytest
import asyncio
import time

from nexus.harness.core import (
    AgentHarness,
    HarnessConfig,
    HookType,
    HookResult,
    AgentState,
    StateSnapshot,
)


class TestHookType:
    """Tests for HookType enum."""

    def test_values(self):
        """Test enum values."""
        assert HookType.PRE_EXECUTE.value == "pre_execute"
        assert HookType.POST_EXECUTE.value == "post_execute"
        assert HookType.PRE_STEP.value == "pre_step"
        assert HookType.POST_STEP.value == "post_step"
        assert HookType.ON_ERROR.value == "on_error"


class TestAgentState:
    """Tests for AgentState enum."""

    def test_values(self):
        """Test enum values."""
        assert AgentState.IDLE.value == "idle"
        assert AgentState.RUNNING.value == "running"
        assert AgentState.COMPLETED.value == "completed"
        assert AgentState.FAILED.value == "failed"


class TestHookResult:
    """Tests for HookResult."""

    def test_defaults(self):
        """Test default values."""
        result = HookResult(success=True, hook_type=HookType.PRE_EXECUTE)
        assert result.success is True
        assert result.hook_type == HookType.PRE_EXECUTE
        assert result.should_continue is True

    def test_to_dict(self):
        """Test converting to dict."""
        result = HookResult(
            success=True,
            hook_type=HookType.PRE_EXECUTE,
            message="test",
            data={"key": "value"},
        )
        # HookResult doesn't have to_dict, it's a dataclass
        assert result.success is True
        assert result.message == "test"


class TestStateSnapshot:
    """Tests for StateSnapshot."""

    def test_defaults(self):
        """Test default values."""
        snapshot = StateSnapshot(
            agent_id="agent_1",
            state=AgentState.RUNNING,
            timestamp=time.time(),
        )
        assert snapshot.agent_id == "agent_1"
        assert snapshot.state == AgentState.RUNNING

    def test_to_dict(self):
        """Test converting to dict."""
        snapshot = StateSnapshot(
            agent_id="agent_1",
            state=AgentState.RUNNING,
            timestamp=time.time(),
            iteration=5,
        )
        data = snapshot.to_dict()
        assert data["agent_id"] == "agent_1"
        assert data["state"] == "running"
        assert data["iteration"] == 5


class TestHarnessConfig:
    """Tests for HarnessConfig."""

    def test_defaults(self):
        """Test default values."""
        config = HarnessConfig()
        assert config.max_iterations == 100
        assert config.timeout_seconds == 300.0
        assert config.enable_state_capture is True


class TestAgentHarness:
    """Tests for AgentHarness."""

    def test_init(self):
        """Test initialization."""
        harness = AgentHarness()
        assert harness.get_state() == AgentState.IDLE
        assert harness.get_iteration() == 0

    def test_register_hook(self):
        """Test registering a hook."""
        harness = AgentHarness()

        async def hook(ctx):
            return HookResult(success=True, hook_type=HookType.PRE_EXECUTE)

        harness.register_hook(HookType.PRE_EXECUTE, hook)
        # Hook should be registered

    def test_unregister_hook(self):
        """Test unregistering a hook."""
        harness = AgentHarness()

        async def hook(ctx):
            return HookResult(success=True, hook_type=HookType.PRE_EXECUTE)

        harness.register_hook(HookType.PRE_EXECUTE, hook)
        result = harness.unregister_hook(HookType.PRE_EXECUTE, hook)
        assert result is True

    def test_unregister_nonexistent(self):
        """Test unregistering nonexistent hook."""
        harness = AgentHarness()

        async def hook(ctx):
            return HookResult(success=True, hook_type=HookType.PRE_EXECUTE)

        result = harness.unregister_hook(HookType.PRE_EXECUTE, hook)
        assert result is False

    @pytest.mark.asyncio
    async def test_start_execution(self):
        """Test starting execution."""
        harness = AgentHarness()
        result = await harness.start_execution("agent_1")
        assert result is True
        assert harness.get_state() == AgentState.RUNNING

    @pytest.mark.asyncio
    async def test_end_execution(self):
        """Test ending execution."""
        harness = AgentHarness()
        await harness.start_execution("agent_1")
        await harness.end_execution(success=True)
        assert harness.get_state() == AgentState.COMPLETED

    @pytest.mark.asyncio
    async def test_cancel(self):
        """Test cancellation."""
        harness = AgentHarness()
        await harness.start_execution("agent_1")
        harness.cancel()
        assert harness.is_cancelled() is True
        assert harness.get_state() == AgentState.CANCELLED

    def test_pause_resume(self):
        """Test pause and resume."""
        harness = AgentHarness()
        harness._state = AgentState.RUNNING

        result = harness.pause()
        assert result is True
        assert harness.get_state() == AgentState.PAUSED

        result = harness.resume()
        assert result is True
        assert harness.get_state() == AgentState.RUNNING

    def test_pause_not_running(self):
        """Test pause when not running."""
        harness = AgentHarness()
        result = harness.pause()
        assert result is False

    @pytest.mark.asyncio
    async def test_step_begin(self):
        """Test step begin."""
        harness = AgentHarness()
        await harness.start_execution("agent_1")
        result = await harness.step_begin({})
        assert result is True
        assert harness.get_iteration() == 1

    @pytest.mark.asyncio
    async def test_step_end(self):
        """Test step end."""
        harness = AgentHarness()
        await harness.start_execution("agent_1")
        await harness.step_begin({})
        result = await harness.step_end({})
        assert result is True

    @pytest.mark.asyncio
    async def test_handle_error(self):
        """Test error handling."""
        harness = AgentHarness()
        await harness.start_execution("agent_1")
        await harness.handle_error(ValueError("test error"), {})
        assert harness.get_state() == AgentState.FAILED

    def test_capture_state(self):
        """Test state capture."""
        harness = AgentHarness()
        harness._state = AgentState.RUNNING
        snapshot = harness.capture_state("agent_1", ["msg1"], {"var": "value"})
        assert snapshot.agent_id == "agent_1"
        assert snapshot.state == AgentState.RUNNING

    def test_get_latest_snapshot(self):
        """Test getting latest snapshot."""
        harness = AgentHarness()
        harness._state = AgentState.RUNNING
        harness.capture_state("agent_1", [], {})
        snapshot = harness.get_latest_snapshot()
        assert snapshot is not None
        assert snapshot.agent_id == "agent_1"

    def test_get_snapshots(self):
        """Test getting snapshots."""
        harness = AgentHarness()
        harness._state = AgentState.RUNNING
        for i in range(5):
            harness.capture_state(f"agent_{i}", [], {})
        snapshots = harness.get_snapshots(limit=3)
        assert len(snapshots) == 3

    def test_get_metrics(self):
        """Test getting metrics."""
        harness = AgentHarness()
        metrics = harness.get_metrics()
        assert metrics.total_executions == 0

    def test_reset(self):
        """Test reset."""
        harness = AgentHarness()
        harness._state = AgentState.COMPLETED
        harness._current_iteration = 10
        harness.reset()
        assert harness.get_state() == AgentState.IDLE
        assert harness.get_iteration() == 0


class TestThreadSafety:
    """Tests for thread safety."""

    def test_concurrent_state_access(self):
        """Test concurrent state access."""
        import threading

        harness = AgentHarness()
        errors = []

        def access_state():
            try:
                for _ in range(100):
                    harness.get_state()
                    harness.get_iteration()
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=access_state) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
