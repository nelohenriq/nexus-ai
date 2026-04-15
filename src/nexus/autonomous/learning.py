"""Learning System - Pattern recognition and performance optimization."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import json

logger = logging.getLogger(__name__)


class PatternType(Enum):
    """Types of patterns."""

    SUCCESS = "success"
    FAILURE = "failure"
    PERFORMANCE = "performance"
    BEHAVIOR = "behavior"
    USAGE = "usage"


class OptimizationType(Enum):
    """Types of optimizations."""

    CACHING = "caching"
    BATCHING = "batching"
    PARALLELIZATION = "parallelization"
    RETRY_STRATEGY = "retry_strategy"
    TIMEOUT_ADJUSTMENT = "timeout_adjustment"


@dataclass
class Observation:
    """An observation for learning."""

    id: str
    pattern_type: PatternType
    component: str
    action: str
    context: Dict[str, Any]
    outcome: str
    metrics: Dict[str, float] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class Pattern:
    """A learned pattern."""

    id: str
    pattern_type: PatternType
    component: str
    conditions: Dict[str, Any]
    predicted_outcome: str
    confidence: float
    occurrences: int = 1
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)


@dataclass
class Optimization:
    """A performance optimization."""

    id: str
    optimization_type: OptimizationType
    component: str
    parameters: Dict[str, Any]
    expected_improvement: float
    actual_improvement: Optional[float] = None
    applied: bool = False
    timestamp: float = field(default_factory=time.time)


@dataclass
class Feedback:
    """Feedback for learning."""

    component: str
    action: str
    success: bool
    score: float
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class LearningSystem:
    """Learning system for pattern recognition and optimization."""

    def __init__(self, persistence_enabled: bool = True):
        self.persistence_enabled = persistence_enabled
        self._observations: List[Observation] = []
        self._patterns: Dict[str, Pattern] = {}
        self._optimizations: Dict[str, Optimization] = {}
        self._feedback_history: List[Feedback] = []
        self._component_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {
                "total_calls": 0,
                "successes": 0,
                "failures": 0,
                "total_time": 0.0,
                "avg_time": 0.0,
            }
        )
        self._lock = threading.RLock()
        self._observation_counter = 0
        self._pattern_counter = 0
        self._optimization_counter = 0
        self._on_pattern_detected: List[Callable] = []
        self._on_optimization_suggested: List[Callable] = []
        self._stats = {
            "observations_recorded": 0,
            "patterns_detected": 0,
            "optimizations_suggested": 0,
            "optimizations_applied": 0,
        }

    def observe(
        self,
        pattern_type: PatternType,
        component: str,
        action: str,
        context: Dict[str, Any],
        outcome: str,
        metrics: Optional[Dict[str, float]] = None,
    ) -> Observation:
        """Record an observation."""
        with self._lock:
            self._observation_counter += 1
            observation = Observation(
                id=f"obs_{self._observation_counter}",
                pattern_type=pattern_type,
                component=component,
                action=action,
                context=context,
                outcome=outcome,
                metrics=metrics or {},
            )
            self._observations.append(observation)
            self._stats["observations_recorded"] += 1

        self._update_component_stats(component, outcome, metrics)

        if len(self._observations) % 10 == 0:
            asyncio.create_task(self._analyze_patterns())

        return observation

    def _update_component_stats(
        self,
        component: str,
        outcome: str,
        metrics: Optional[Dict[str, float]],
    ) -> None:
        """Update component statistics."""
        stats = self._component_stats[component]
        stats["total_calls"] += 1

        if outcome == "success":
            stats["successes"] += 1
        elif outcome == "failure":
            stats["failures"] += 1

        if metrics and "duration" in metrics:
            stats["total_time"] += metrics["duration"]
            stats["avg_time"] = stats["total_time"] / stats["total_calls"]

    async def _analyze_patterns(self) -> None:
        """Analyze observations for patterns."""
        with self._lock:
            recent = self._observations[-50:]

        for pattern_type in PatternType:
            type_observations = [o for o in recent if o.pattern_type == pattern_type]

            if len(type_observations) < 3:
                continue

            grouped: Dict[str, List[Observation]] = defaultdict(list)
            for obs in type_observations:
                key = f"{obs.component}:{obs.action}"
                grouped[key].append(obs)

            for key, observations in grouped.items():
                if len(observations) < 3:
                    continue

                component, action = key.split(":", 1)

                success_rate = sum(1 for o in observations if o.outcome == "success") / len(
                    observations
                )

                if success_rate >= 0.8 or success_rate <= 0.2:
                    await self._record_pattern(
                        pattern_type=pattern_type,
                        component=component,
                        conditions={"action": action},
                        predicted_outcome="success" if success_rate >= 0.8 else "failure",
                        confidence=abs(success_rate - 0.5) * 2,
                        occurrences=len(observations),
                    )

    async def _record_pattern(
        self,
        pattern_type: PatternType,
        component: str,
        conditions: Dict[str, Any],
        predicted_outcome: str,
        confidence: float,
        occurrences: int,
    ) -> Pattern:
        """Record a detected pattern."""
        with self._lock:
            self._pattern_counter += 1
            pattern = Pattern(
                id=f"pattern_{self._pattern_counter}",
                pattern_type=pattern_type,
                component=component,
                conditions=conditions,
                predicted_outcome=predicted_outcome,
                confidence=confidence,
                occurrences=occurrences,
            )
            self._patterns[pattern.id] = pattern
            self._stats["patterns_detected"] += 1

        logger.info(f"Pattern detected: {pattern.id} ({confidence:.2f} confidence)")

        for callback in self._on_pattern_detected:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(pattern)
                else:
                    callback(pattern)
            except Exception as e:
                logger.error(f"Pattern callback error: {e}")

        await self._suggest_optimizations(pattern)

        return pattern

    async def _suggest_optimizations(self, pattern: Pattern) -> None:
        """Suggest optimizations based on pattern."""
        if pattern.predicted_outcome == "failure":
            optimization = self._create_optimization(
                optimization_type=OptimizationType.RETRY_STRATEGY,
                component=pattern.component,
                parameters={
                    "max_retries": 3,
                    "backoff": "exponential",
                },
                expected_improvement=0.3,
            )

            for callback in self._on_optimization_suggested:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(optimization)
                    else:
                        callback(optimization)
                except Exception as e:
                    logger.error(f"Optimization callback error: {e}")

        stats = self._component_stats.get(pattern.component, {})
        if stats.get("avg_time", 0) > 1.0:
            self._create_optimization(
                optimization_type=OptimizationType.CACHING,
                component=pattern.component,
                parameters={
                    "cache_ttl": 300,
                    "cache_key_pattern": "action:{action}:params:{params}",
                },
                expected_improvement=0.5,
            )

    def _create_optimization(
        self,
        optimization_type: OptimizationType,
        component: str,
        parameters: Dict[str, Any],
        expected_improvement: float,
    ) -> Optimization:
        """Create an optimization suggestion."""
        with self._lock:
            self._optimization_counter += 1
            optimization = Optimization(
                id=f"opt_{self._optimization_counter}",
                optimization_type=optimization_type,
                component=component,
                parameters=parameters,
                expected_improvement=expected_improvement,
            )
            self._optimizations[optimization.id] = optimization
            self._stats["optimizations_suggested"] += 1

        logger.info(f"Optimization suggested: {optimization.id} for {component}")
        return optimization

    def apply_optimization(self, optimization_id: str) -> bool:
        """Mark an optimization as applied."""
        with self._lock:
            optimization = self._optimizations.get(optimization_id)
            if not optimization:
                return False

            optimization.applied = True
            self._stats["optimizations_applied"] += 1
            logger.info(f"Applied optimization: {optimization_id}")
            return True

    def record_feedback(
        self,
        component: str,
        action: str,
        success: bool,
        score: float,
        details: Optional[Dict[str, Any]] = None,
    ) -> Feedback:
        """Record feedback for learning."""
        feedback = Feedback(
            component=component,
            action=action,
            success=success,
            score=score,
            details=details or {},
        )

        with self._lock:
            self._feedback_history.append(feedback)

        return feedback

    def incorporate_feedback(self) -> None:
        """Incorporate feedback into learning."""
        recent_feedback = self._feedback_history[-20:]

        for feedback in recent_feedback:
            self._adjust_for_feedback(feedback)

    def _adjust_for_feedback(self, feedback: Feedback) -> None:
        """Adjust patterns based on feedback."""
        for pattern in self._patterns.values():
            if pattern.component == feedback.component:
                if feedback.success:
                    pattern.confidence = min(1.0, pattern.confidence + 0.05)
                else:
                    pattern.confidence = max(0.0, pattern.confidence - 0.05)

    def get_patterns(
        self,
        pattern_type: Optional[PatternType] = None,
        component: Optional[str] = None,
        min_confidence: float = 0.0,
    ) -> List[Pattern]:
        """Get patterns with optional filtering."""
        with self._lock:
            patterns = list(self._patterns.values())

        if pattern_type:
            patterns = [p for p in patterns if p.pattern_type == pattern_type]
        if component:
            patterns = [p for p in patterns if p.component == component]
        if min_confidence:
            patterns = [p for p in patterns if p.confidence >= min_confidence]

        return patterns

    def get_optimizations(
        self,
        applied: Optional[bool] = None,
        component: Optional[str] = None,
    ) -> List[Optimization]:
        """Get optimizations with optional filtering."""
        with self._lock:
            optimizations = list(self._optimizations.values())

        if applied is not None:
            optimizations = [o for o in optimizations if o.applied == applied]
        if component:
            optimizations = [o for o in optimizations if o.component == component]

        return optimizations

    def predict_outcome(
        self,
        component: str,
        action: str,
        context: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Predict outcome based on learned patterns."""
        matching_patterns = []

        for pattern in self._patterns.values():
            if pattern.component == component:
                if pattern.conditions.get("action") == action:
                    matching_patterns.append(pattern)

        if not matching_patterns:
            return None

        best_pattern = max(matching_patterns, key=lambda p: p.confidence)

        return {
            "predicted_outcome": best_pattern.predicted_outcome,
            "confidence": best_pattern.confidence,
            "pattern_id": best_pattern.id,
        }

    def get_component_stats(self, component: str) -> Dict[str, Any]:
        """Get statistics for a component."""
        return self._component_stats.get(component, {}).copy()

    def get_all_stats(self) -> Dict[str, Any]:
        """Get all component statistics."""
        return dict(self._component_stats)

    def get_learning_stats(self) -> Dict[str, Any]:
        """Get learning system statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_observations": len(self._observations),
                "total_patterns": len(self._patterns),
                "total_optimizations": len(self._optimizations),
                "total_feedback": len(self._feedback_history),
                "components_tracked": len(self._component_stats),
            }

    def on_pattern_detected(self, callback: Callable) -> None:
        """Add pattern detection callback."""
        self._on_pattern_detected.append(callback)

    def on_optimization_suggested(self, callback: Callable) -> None:
        """Add optimization suggestion callback."""
        self._on_optimization_suggested.append(callback)

    def save_state(self) -> Dict[str, Any]:
        """Save learning state for persistence."""
        with self._lock:
            return {
                "patterns": [
                    {
                        "id": p.id,
                        "pattern_type": p.pattern_type.value,
                        "component": p.component,
                        "conditions": p.conditions,
                        "predicted_outcome": p.predicted_outcome,
                        "confidence": p.confidence,
                        "occurrences": p.occurrences,
                    }
                    for p in self._patterns.values()
                ],
                "component_stats": dict(self._component_stats),
            }

    def restore_state(self, state: Dict[str, Any]) -> None:
        """Restore learning state from persistence."""
        for pattern_data in state.get("patterns", []):
            pattern = Pattern(
                id=pattern_data["id"],
                pattern_type=PatternType(pattern_data["pattern_type"]),
                component=pattern_data["component"],
                conditions=pattern_data["conditions"],
                predicted_outcome=pattern_data["predicted_outcome"],
                confidence=pattern_data["confidence"],
                occurrences=pattern_data["occurrences"],
            )
            self._patterns[pattern.id] = pattern

        for component, stats in state.get("component_stats", {}).items():
            self._component_stats[component] = stats
