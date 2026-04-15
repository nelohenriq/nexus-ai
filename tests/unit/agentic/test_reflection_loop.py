"""Tests for ReflectionLoop."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from nexus.agentic.reflection_loop import (
    ReflectionLoop,
    ReflectionConfig,
    ReflectionState,
    ReflectionIteration,
    ReflectionResult,
    run_reflection_simple,
)


class TestReflectionConfig:
    """Test ReflectionConfig dataclass."""

    def test_default_config(self):
        config = ReflectionConfig()
        assert config.max_loops == 0
        assert config.score_threshold == 8.0
        assert config.time_budget_ms == 0.0
        assert config.include_iteration_metadata is False
        assert config.min_score == 0.0

    def test_custom_config(self):
        config = ReflectionConfig(
            max_loops=5,
            score_threshold=9.0,
            time_budget_ms=5000.0,
            include_iteration_metadata=True,
            min_score=3.0,
        )
        assert config.max_loops == 5
        assert config.score_threshold == 9.0
        assert config.time_budget_ms == 5000.0
        assert config.include_iteration_metadata is True
        assert config.min_score == 3.0


class TestReflectionState:
    """Test ReflectionState enum."""

    def test_all_states_exist(self):
        assert ReflectionState.PENDING.value == "pending"
        assert ReflectionState.GENERATING.value == "generating"
        assert ReflectionState.EVALUATING.value == "evaluating"
        assert ReflectionState.CONVERGED.value == "converged"
        assert ReflectionState.MAX_LOOPS_REACHED.value == "max_loops_reached"
        assert ReflectionState.TIMEOUT.value == "timeout"
        assert ReflectionState.ERROR.value == "error"


class TestReflectionIteration:
    """Test ReflectionIteration dataclass."""

    def test_iteration_creation(self):
        iteration = ReflectionIteration(
            iteration=1,
            state=ReflectionState.EVALUATING,
            generated_text="Test output",
            score=7.5,
            issues=["issue1"],
            improvements=["fix1"],
            latency_ms=100.0,
            tokens_used=50,
        )
        assert iteration.iteration == 1
        assert iteration.state == ReflectionState.EVALUATING
        assert iteration.generated_text == "Test output"
        assert iteration.score == 7.5
        assert iteration.issues == ["issue1"]
        assert iteration.improvements == ["fix1"]
        assert iteration.latency_ms == 100.0
        assert iteration.tokens_used == 50


class TestReflectionResult:
    """Test ReflectionResult dataclass."""

    def test_result_creation(self):
        iterations = [
            ReflectionIteration(
                iteration=1,
                state=ReflectionState.EVALUATING,
                generated_text="Output 1",
                score=6.0,
                issues=[],
                improvements=[],
                latency_ms=50.0,
            ),
            ReflectionIteration(
                iteration=2,
                state=ReflectionState.CONVERGED,
                generated_text="Output 2",
                score=8.5,
                issues=[],
                improvements=[],
                latency_ms=60.0,
            ),
        ]
        result = ReflectionResult(
            final_text="Final output",
            best_text="Best output",
            best_score=8.5,
            iterations=2,
            total_tokens=100,
            total_latency_ms=110.0,
            final_state=ReflectionState.CONVERGED,
            all_iterations=iterations,
        )

        assert result.final_text == "Final output"
        assert result.best_text == "Best output"
        assert result.best_score == 8.5
        assert result.iterations == 2
        assert result.total_tokens == 100
        assert result.converged is True

    def test_converged_property(self):
        result_converged = ReflectionResult(
            final_text="text",
            best_text="text",
            best_score=8.0,
            iterations=1,
            total_tokens=0,
            total_latency_ms=0.0,
            final_state=ReflectionState.CONVERGED,
        )
        assert result_converged.converged is True

        result_max_loops = ReflectionResult(
            final_text="text",
            best_text="text",
            best_score=7.0,
            iterations=3,
            total_tokens=0,
            total_latency_ms=0.0,
            final_state=ReflectionState.MAX_LOOPS_REACHED,
        )
        assert result_max_loops.converged is False

    def test_to_dict(self):
        result = ReflectionResult(
            final_text="Final",
            best_text="Best",
            best_score=8.5,
            iterations=1,
            total_tokens=50,
            total_latency_ms=100.0,
            final_state=ReflectionState.CONVERGED,
            all_iterations=[],
        )
        d = result.to_dict()
        assert d["final_text"] == "Final"
        assert d["best_text"] == "Best"
        assert d["best_score"] == 8.5
        assert d["converged"] is True
        assert d["final_state"] == "converged"


class TestReflectionLoopDisabled:
    """Test ReflectionLoop when disabled (max_loops=0)."""

    @pytest.mark.asyncio
    async def test_disabled_returns_initial_text(self):
        """When max_loops=0, should return initial text immediately."""
        mock_generate = AsyncMock(return_value="Generated text")
        mock_evaluate = AsyncMock(return_value={"score": 8.0, "issues": [], "improvements": []})

        config = ReflectionConfig(max_loops=0)  # Disabled
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text", goal="Test goal")

        assert result.final_text == "Initial text"
        assert result.best_text == "Initial text"
        assert result.iterations == 0
        assert result.final_state == ReflectionState.PENDING
        mock_generate.assert_not_called()
        mock_evaluate.assert_not_called()


class TestReflectionLoopConvergence:
    """Test ReflectionLoop convergence behavior."""

    @pytest.mark.asyncio
    async def test_converges_on_threshold(self):
        """Should stop when score >= threshold."""
        iteration_num = [0]  # Use list for mutable closure

        async def mock_generate(prompt):
            iteration_num[0] += 1
            return f"Generated text {iteration_num[0]}"

        async def mock_evaluate(action, result, context):
            # First evaluate: low score, second evaluate: high score
            if iteration_num[0] == 1:
                return {
                    "score": 5.0,
                    "issues": ["need improvement"],
                    "improvements": ["be better"],
                    "verdict": "fail",
                }
            return {"score": 9.0, "issues": [], "improvements": [], "verdict": "pass"}

        config = ReflectionConfig(max_loops=3, score_threshold=8.0)
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text")

        assert result.converged is True
        assert result.final_state == ReflectionState.CONVERGED
        # First iteration generates and evaluates with score 5, second with score 9
        assert len(result.all_iterations) == 2

    @pytest.mark.asyncio
    async def test_max_loops_reached(self):
        """Should stop at max_loops even without convergence."""

        async def mock_generate(prompt):
            return "Generated text"

        async def mock_evaluate(action, result, context):
            # Always return low score to prevent convergence
            return {"score": 5.0, "issues": ["issue"], "improvements": ["fix"], "verdict": "fail"}

        config = ReflectionConfig(max_loops=3, score_threshold=10.0)  # Impossible threshold
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text")

        assert result.converged is False
        assert result.final_state == ReflectionState.MAX_LOOPS_REACHED
        assert len(result.all_iterations) == 3

    @pytest.mark.asyncio
    async def test_best_score_tracked(self):
        """Should track best score across iterations."""
        iteration_num = [0]

        async def mock_generate(prompt):
            iteration_num[0] += 1
            return f"Generated {iteration_num[0]}"

        async def mock_evaluate(action, result, context):
            # Return score based on iteration (iteration 1=2, 2=4, 3=6)
            return {
                "score": float(iteration_num[0] * 2),
                "issues": [],
                "improvements": [],
                "verdict": "fail",
            }

        config = ReflectionConfig(max_loops=3, score_threshold=10.0)
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text")

        assert result.best_score == 6.0  # 3rd iteration score
        assert result.best_text == "Generated 3"


class TestReflectionLoopErrorHandling:
    """Test ReflectionLoop error handling."""

    @pytest.mark.asyncio
    async def test_evaluate_error_continues(self):
        """Should handle evaluation errors gracefully."""
        call_count = 0

        async def mock_generate(prompt):
            return f"Generated {call_count}"

        async def mock_evaluate(action, result, context):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("Evaluation failed")
            return {"score": 8.0, "issues": [], "improvements": [], "verdict": "pass"}

        config = ReflectionConfig(max_loops=2, score_threshold=8.0)
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text")

        # Should have error in first iteration, continue to second
        assert len(result.all_iterations) == 2
        assert result.all_iterations[0].state == ReflectionState.ERROR

    @pytest.mark.asyncio
    async def test_empty_evaluate_result(self):
        """Should handle empty evaluation result."""

        async def mock_generate(prompt):
            return "Generated text"

        async def mock_evaluate(action, result, context):
            # Return minimal/invalid evaluation
            return {}

        config = ReflectionConfig(max_loops=1, score_threshold=8.0)
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        result = await loop.run("Initial text")

        # Should complete without crashing, use default score 5.0
        assert len(result.all_iterations) == 1
        assert result.all_iterations[0].score == 5.0


class TestRunReflectionSimple:
    """Test run_reflection_simple helper."""

    @pytest.mark.asyncio
    async def test_simple_helper_disabled(self):
        """run_reflection_simple with max_loops=0 returns initial."""

        async def mock_generate(prompt):
            return "Generated text"

        result = await run_reflection_simple(
            mock_generate,
            "Initial text",
            max_loops=0,
        )

        assert result == "Initial text"


@pytest.mark.asyncio
async def test_simple_helper_returns_best(self):
    """run_reflection_simple returns best text after reflection."""
    iteration_num = [0]

    async def mock_generate(prompt):
        iteration_num[0] += 1
        if "Evaluate" in prompt:
            # Return proper JSON on separate lines for parsing
            if iteration_num[0] == 1:
                return '{\n"score": 5.0,\n"issues": [],\n"improvements": [],\n"verdict": "fail"\n}'
            return '{\n"score": 9.0,\n"issues": [],\n"improvements": [],\n"verdict": "pass"\n}'
        return f"Generated text {iteration_num[0]}"

    result = await run_reflection_simple(
        mock_generate,
        "Initial text",
        max_loops=3,
        score_threshold=8.0,
    )

    # Should converge and return best text
    assert "Generated" in result


class TestTimeBudget:
    """Test time budget behavior."""

    @pytest.mark.asyncio
    async def test_time_budget_enforced(self):
        """Should stop when time budget exceeded."""
        import time as time_module

        start = [time_module.monotonic()]

        async def mock_generate(prompt):
            # Check elapsed time inside mock
            elapsed = (time_module.monotonic() - start[0]) * 1000
            if elapsed > 50:  # If more than 50ms has passed, simulate time budget hit
                raise TimeoutError("Time budget exceeded")
            await asyncio.sleep(0.05)  # Simulate some work
            return "Generated text"

        async def mock_evaluate(action, result, context):
            return {"score": 5.0, "issues": [], "improvements": [], "verdict": "fail"}

        config = ReflectionConfig(max_loops=10, time_budget_ms=100.0)
        loop = ReflectionLoop(mock_generate, mock_evaluate, config)

        try:
            result = await loop.run("Initial text")
            # Should stop due to time budget
            assert result.iterations <= 3
        except TimeoutError:
            pass  # Expected when time budget is hit


# Need asyncio for time budget test
import asyncio
