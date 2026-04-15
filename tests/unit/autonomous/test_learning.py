"""Unit tests for Learning System."""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

from nexus.autonomous.learning import (
    LearningSystem,
    Observation,
    Pattern,
    Optimization,
    Feedback,
    PatternType,
    OptimizationType,
)


class TestLearningSystem:
    """Tests for LearningSystem."""

    def test_init(self):
        """Test initialization."""
        learning = LearningSystem()
        assert learning._observations == []
        assert learning._patterns == {}
        assert learning._optimizations == {}

    def test_init_with_persistence_disabled(self):
        """Test initialization with persistence disabled."""
        learning = LearningSystem(persistence_enabled=False)
        assert learning.persistence_enabled is False

    def test_observe(self):
        """Test recording an observation."""
        learning = LearningSystem()

        obs = learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch_data",
            context={"endpoint": "/users"},
            outcome="success",
            metrics={"duration": 0.5},
        )

        assert obs.pattern_type == PatternType.SUCCESS
        assert obs.component == "api"
        assert obs.action == "fetch_data"
        assert obs.outcome == "success"
        assert obs.metrics["duration"] == 0.5
        assert len(learning._observations) == 1

    def test_observe_updates_stats(self):
        """Test that observation updates component stats."""
        learning = LearningSystem()

        learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch",
            context={},
            outcome="success",
            metrics={"duration": 0.5},
        )

        stats = learning.get_component_stats("api")
        assert stats["total_calls"] == 1
        assert stats["successes"] == 1
        assert stats["avg_time"] == 0.5

    def test_observe_failure(self):
        """Test recording a failure observation."""
        learning = LearningSystem()

        learning.observe(
            pattern_type=PatternType.FAILURE,
            component="api",
            action="fetch",
            context={},
            outcome="failure",
        )

        stats = learning.get_component_stats("api")
        assert stats["failures"] == 1

    @pytest.mark.asyncio
    async def test_pattern_detection(self):
        """Test pattern detection from observations."""
        learning = LearningSystem()

        for i in range(10):
            learning.observe(
                pattern_type=PatternType.SUCCESS,
                component="api",
                action="fetch",
                context={},
                outcome="success",
            )

        await learning._analyze_patterns()

        patterns = learning.get_patterns(component="api")
        assert len(patterns) >= 1

    def test_record_feedback(self):
        """Test recording feedback."""
        learning = LearningSystem()

        feedback = learning.record_feedback(
            component="api",
            action="fetch",
            success=True,
            score=0.95,
            details={"latency": "low"},
        )

        assert feedback.component == "api"
        assert feedback.success is True
        assert feedback.score == 0.95
        assert len(learning._feedback_history) == 1

    def test_incorporate_feedback(self):
        """Test incorporating feedback into learning."""
        learning = LearningSystem()

        pattern = Pattern(
            id="pattern_1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            conditions={"action": "fetch"},
            predicted_outcome="success",
            confidence=0.8,
        )
        learning._patterns["pattern_1"] = pattern

        learning.record_feedback("api", "fetch", True, 0.95)
        learning.incorporate_feedback()

        assert pattern.confidence > 0.8

    def test_get_patterns(self):
        """Test getting patterns with filters."""
        learning = LearningSystem()

        learning._patterns["p1"] = Pattern(
            id="p1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            conditions={},
            predicted_outcome="success",
            confidence=0.9,
        )
        learning._patterns["p2"] = Pattern(
            id="p2",
            pattern_type=PatternType.FAILURE,
            component="db",
            conditions={},
            predicted_outcome="failure",
            confidence=0.5,
        )

        patterns = learning.get_patterns()
        assert len(patterns) == 2

        patterns = learning.get_patterns(pattern_type=PatternType.SUCCESS)
        assert len(patterns) == 1

        patterns = learning.get_patterns(component="db")
        assert len(patterns) == 1

        patterns = learning.get_patterns(min_confidence=0.8)
        assert len(patterns) == 1

    def test_get_optimizations(self):
        """Test getting optimizations with filters."""
        learning = LearningSystem()

        learning._optimizations["o1"] = Optimization(
            id="o1",
            optimization_type=OptimizationType.CACHING,
            component="api",
            parameters={"ttl": 300},
            expected_improvement=0.5,
            applied=True,
        )
        learning._optimizations["o2"] = Optimization(
            id="o2",
            optimization_type=OptimizationType.BATCHING,
            component="db",
            parameters={"batch_size": 100},
            expected_improvement=0.3,
            applied=False,
        )

        opts = learning.get_optimizations()
        assert len(opts) == 2

        opts = learning.get_optimizations(applied=True)
        assert len(opts) == 1

        opts = learning.get_optimizations(component="db")
        assert len(opts) == 1

    def test_apply_optimization(self):
        """Test applying an optimization."""
        learning = LearningSystem()

        learning._optimizations["o1"] = Optimization(
            id="o1",
            optimization_type=OptimizationType.CACHING,
            component="api",
            parameters={"ttl": 300},
            expected_improvement=0.5,
        )

        result = learning.apply_optimization("o1")
        assert result is True
        assert learning._optimizations["o1"].applied is True

    def test_apply_optimization_nonexistent(self):
        """Test applying nonexistent optimization."""
        learning = LearningSystem()
        result = learning.apply_optimization("nonexistent")
        assert result is False

    def test_predict_outcome(self):
        """Test predicting outcome."""
        learning = LearningSystem()

        learning._patterns["p1"] = Pattern(
            id="p1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            conditions={"action": "fetch"},
            predicted_outcome="success",
            confidence=0.9,
        )

        prediction = learning.predict_outcome("api", "fetch", {})

        assert prediction is not None
        assert prediction["predicted_outcome"] == "success"
        assert prediction["confidence"] == 0.9
        assert prediction["pattern_id"] == "p1"

    def test_predict_outcome_no_match(self):
        """Test prediction with no matching pattern."""
        learning = LearningSystem()

        prediction = learning.predict_outcome("unknown", "action", {})
        assert prediction is None

    def test_get_component_stats(self):
        """Test getting component statistics."""
        learning = LearningSystem()

        learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch",
            context={},
            outcome="success",
            metrics={"duration": 0.5},
        )

        stats = learning.get_component_stats("api")
        assert stats["total_calls"] == 1
        assert stats["successes"] == 1

    def test_get_component_stats_unknown(self):
        """Test getting stats for unknown component."""
        learning = LearningSystem()
        stats = learning.get_component_stats("unknown")
        assert stats == {}

    def test_get_all_stats(self):
        """Test getting all component statistics."""
        learning = LearningSystem()

        learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch",
            context={},
            outcome="success",
        )
        learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="db",
            action="query",
            context={},
            outcome="success",
        )

        stats = learning.get_all_stats()
        assert "api" in stats
        assert "db" in stats

    def test_get_learning_stats(self):
        """Test getting learning system statistics."""
        learning = LearningSystem()

        learning.observe(
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch",
            context={},
            outcome="success",
        )

        stats = learning.get_learning_stats()

        assert stats["observations_recorded"] == 1
        assert stats["total_observations"] == 1
        assert stats["components_tracked"] == 1

    def test_on_pattern_detected(self):
        """Test pattern detection callback registration."""
        learning = LearningSystem()
        callback = MagicMock()
        learning.on_pattern_detected(callback)

        assert callback in learning._on_pattern_detected

    def test_on_optimization_suggested(self):
        """Test optimization suggestion callback registration."""
        learning = LearningSystem()
        callback = MagicMock()
        learning.on_optimization_suggested(callback)

        assert callback in learning._on_optimization_suggested

    def test_save_state(self):
        """Test saving learning state."""
        learning = LearningSystem()

        learning._patterns["p1"] = Pattern(
            id="p1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            conditions={"action": "fetch"},
            predicted_outcome="success",
            confidence=0.9,
            occurrences=5,
        )
        learning._component_stats["api"] = {"total_calls": 10}

        state = learning.save_state()

        assert len(state["patterns"]) == 1
        assert state["patterns"][0]["id"] == "p1"
        assert "api" in state["component_stats"]

    def test_restore_state(self):
        """Test restoring learning state."""
        learning = LearningSystem()

        state = {
            "patterns": [
                {
                    "id": "p1",
                    "pattern_type": "success",
                    "component": "api",
                    "conditions": {"action": "fetch"},
                    "predicted_outcome": "success",
                    "confidence": 0.9,
                    "occurrences": 5,
                }
            ],
            "component_stats": {
                "api": {
                    "total_calls": 10,
                    "successes": 8,
                    "failures": 2,
                    "total_time": 5.0,
                    "avg_time": 0.5,
                }
            },
        }

        learning.restore_state(state)

        assert len(learning._patterns) == 1
        assert "p1" in learning._patterns
        assert learning._component_stats["api"]["total_calls"] == 10


class TestObservation:
    """Tests for Observation dataclass."""

    def test_defaults(self):
        """Test default values."""
        obs = Observation(
            id="obs_1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            action="fetch",
            context={},
            outcome="success",
        )

        assert obs.id == "obs_1"
        assert obs.pattern_type == PatternType.SUCCESS
        assert obs.metrics == {}
        assert obs.timestamp > 0

    def test_with_metrics(self):
        """Test observation with metrics."""
        obs = Observation(
            id="obs_1",
            pattern_type=PatternType.PERFORMANCE,
            component="api",
            action="fetch",
            context={},
            outcome="success",
            metrics={"duration": 0.5, "memory": 1024},
        )

        assert obs.metrics["duration"] == 0.5
        assert obs.metrics["memory"] == 1024


class TestPattern:
    """Tests for Pattern dataclass."""

    def test_defaults(self):
        """Test default values."""
        pattern = Pattern(
            id="pattern_1",
            pattern_type=PatternType.SUCCESS,
            component="api",
            conditions={},
            predicted_outcome="success",
            confidence=0.8,
        )

        assert pattern.id == "pattern_1"
        assert pattern.occurrences == 1
        assert pattern.first_seen > 0
        assert pattern.last_seen > 0


class TestOptimization:
    """Tests for Optimization dataclass."""

    def test_defaults(self):
        """Test default values."""
        opt = Optimization(
            id="opt_1",
            optimization_type=OptimizationType.CACHING,
            component="api",
            parameters={"ttl": 300},
            expected_improvement=0.5,
        )

        assert opt.id == "opt_1"
        assert opt.applied is False
        assert opt.actual_improvement is None
        assert opt.timestamp > 0


class TestFeedback:
    """Tests for Feedback dataclass."""

    def test_defaults(self):
        """Test default values."""
        feedback = Feedback(
            component="api",
            action="fetch",
            success=True,
            score=0.95,
        )

        assert feedback.component == "api"
        assert feedback.success is True
        assert feedback.score == 0.95
        assert feedback.details == {}
        assert feedback.timestamp > 0

    def test_with_details(self):
        """Test feedback with details."""
        feedback = Feedback(
            component="api",
            action="fetch",
            success=True,
            score=0.95,
            details={"latency": "low", "cache_hit": True},
        )

        assert feedback.details["latency"] == "low"
        assert feedback.details["cache_hit"] is True


class TestPatternType:
    """Tests for PatternType enum."""

    def test_values(self):
        """Test enum values."""
        assert PatternType.SUCCESS.value == "success"
        assert PatternType.FAILURE.value == "failure"
        assert PatternType.PERFORMANCE.value == "performance"
        assert PatternType.BEHAVIOR.value == "behavior"
        assert PatternType.USAGE.value == "usage"


class TestOptimizationType:
    """Tests for OptimizationType enum."""

    def test_values(self):
        """Test enum values."""
        assert OptimizationType.CACHING.value == "caching"
        assert OptimizationType.BATCHING.value == "batching"
        assert OptimizationType.PARALLELIZATION.value == "parallelization"
        assert OptimizationType.RETRY_STRATEGY.value == "retry_strategy"
        assert OptimizationType.TIMEOUT_ADJUSTMENT.value == "timeout_adjustment"
