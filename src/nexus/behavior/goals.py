"""Goal-Driven Execution - Goal parsing, success criteria, and progress tracking.

This module provides:
- Goal definition with success criteria
- Goal parsing from natural language
- Progress tracking
- Verification
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class GoalStatus(Enum):
    """Status of a goal."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GoalPriority(Enum):
    """Priority level of a goal."""

    CRITICAL = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass(slots=True)
class SuccessCriteria:
    """Criteria for determining goal success."""

    name: str
    description: str = ""
    validator: Optional[Callable[[Any], bool]] = None
    is_met: bool = False
    evidence: Optional[str] = None
    checked_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "is_met": self.is_met,
            "evidence": self.evidence,
            "checked_at": self.checked_at,
        }

    def check(self, context: Optional[Any] = None) -> bool:
        """Check if criteria is met.

        Args:
            context: Optional context for validation

        Returns:
            True if criteria is met
        """
        if self.validator is None:
            return self.is_met

        try:
            result = self.validator(context)
            self.is_met = result
            self.checked_at = time.time()
            return result
        except Exception as e:
            logger.warning(f"Criteria validation failed: {e}")
            return False


@dataclass(slots=True)
class ProgressTracker:
    """Tracks progress towards goal completion."""

    total_steps: int = 0
    completed_steps: int = 0
    current_step: str = ""
    progress_percentage: float = 0.0
    milestones: List[Dict[str, Any]] = field(default_factory=list)
    blockers: List[str] = field(default_factory=list)
    started_at: Optional[float] = None
    estimated_completion: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_steps": self.total_steps,
            "completed_steps": self.completed_steps,
            "current_step": self.current_step,
            "progress_percentage": self.progress_percentage,
            "milestones": self.milestones,
            "blockers": self.blockers,
            "started_at": self.started_at,
            "estimated_completion": self.estimated_completion,
        }

    def add_milestone(self, name: str, completed: bool = False) -> None:
        """Add a milestone.

        Args:
            name: Milestone name
            completed: Whether milestone is completed
        """
        self.milestones.append(
            {
                "name": name,
                "completed": completed,
                "timestamp": time.time(),
            }
        )

    def add_blocker(self, blocker: str) -> None:
        """Add a blocker.

        Args:
            blocker: Blocker description
        """
        self.blockers.append(blocker)

    def remove_blocker(self, blocker: str) -> bool:
        """Remove a blocker.

        Args:
            blocker: Blocker to remove

        Returns:
            True if blocker was removed
        """
        if blocker in self.blockers:
            self.blockers.remove(blocker)
            return True
        return False

    def update_progress(self, completed: int, total: Optional[int] = None) -> None:
        """Update progress.

        Args:
            completed: Number of completed steps
            total: Optional new total steps
        """
        if total is not None:
            self.total_steps = total

        self.completed_steps = min(completed, self.total_steps)

        if self.total_steps > 0:
            self.progress_percentage = (self.completed_steps / self.total_steps) * 100

    def start(self) -> None:
        """Start progress tracking."""
        self.started_at = time.time()

    def is_blocked(self) -> bool:
        """Check if progress is blocked.

        Returns:
            True if there are blockers
        """
        return len(self.blockers) > 0


@dataclass
class Goal:
    """A goal with success criteria and progress tracking.

    Features:
    - Success criteria with validators
    - Progress tracking
    - Sub-goal support
    - Verification
    """

    id: str
    name: str
    description: str = ""
    status: GoalStatus = GoalStatus.PENDING
    priority: GoalPriority = GoalPriority.MEDIUM
    success_criteria: List[SuccessCriteria] = field(default_factory=list)
    progress: ProgressTracker = field(default_factory=ProgressTracker)
    sub_goals: List["Goal"] = field(default_factory=list)
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    deadline: Optional[float] = None

    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "success_criteria": [c.to_dict() for c in self.success_criteria],
            "progress": self.progress.to_dict(),
            "sub_goals": [g.to_dict() for g in self.sub_goals],
            "parent_id": self.parent_id,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "deadline": self.deadline,
        }

    def add_criteria(
        self,
        name: str,
        description: str = "",
        validator: Optional[Callable] = None,
    ) -> SuccessCriteria:
        """Add success criteria.

        Args:
            name: Criteria name
            description: Criteria description
            validator: Optional validation function

        Returns:
            Created criteria
        """
        criteria = SuccessCriteria(
            name=name,
            description=description,
            validator=validator,
        )
        self.success_criteria.append(criteria)
        return criteria

    def add_sub_goal(self, goal: "Goal") -> None:
        """Add a sub-goal.

        Args:
            goal: Sub-goal to add
        """
        with self._lock:
            goal.parent_id = self.id
            self.sub_goals.append(goal)

    def start(self) -> None:
        """Mark goal as started."""
        with self._lock:
            self.status = GoalStatus.IN_PROGRESS
            self.started_at = time.time()
            self.progress.start()

    def complete(self) -> bool:
        """Mark goal as completed if all criteria are met.

        Returns:
            True if goal was completed
        """
        with self._lock:
            # Check all criteria
            all_met = all(c.is_met for c in self.success_criteria)

            if not all_met and self.success_criteria:
                logger.warning(f"Cannot complete goal {self.id}: not all criteria met")
                return False

            self.status = GoalStatus.COMPLETED
            self.completed_at = time.time()
            self.progress.update_progress(self.progress.total_steps)

            return True

    def fail(self, reason: str = "") -> None:
        """Mark goal as failed.

        Args:
            reason: Failure reason
        """
        with self._lock:
            self.status = GoalStatus.FAILED
            self.completed_at = time.time()
            self.metadata["failure_reason"] = reason

    def cancel(self) -> None:
        """Cancel the goal."""
        with self._lock:
            self.status = GoalStatus.CANCELLED
            self.completed_at = time.time()

    def block(self, blocker: str) -> None:
        """Block the goal.

        Args:
            blocker: Blocker description
        """
        with self._lock:
            self.status = GoalStatus.BLOCKED
            self.progress.add_blocker(blocker)

    def unblock(self) -> None:
        """Unblock the goal."""
        with self._lock:
            self.progress.blockers.clear()
            if self.status == GoalStatus.BLOCKED:
                self.status = GoalStatus.IN_PROGRESS

    def verify(self, context: Optional[Any] = None) -> Dict[str, bool]:
        """Verify all success criteria.

        Args:
            context: Optional context for validation

        Returns:
            Dictionary of criteria name to is_met
        """
        results = {}
        with self._lock:
            for criteria in self.success_criteria:
                results[criteria.name] = criteria.check(context)
        return results

    def is_complete(self) -> bool:
        """Check if goal is complete.

        Returns:
            True if complete
        """
        return self.status == GoalStatus.COMPLETED

    def is_overdue(self) -> bool:
        """Check if goal is overdue.

        Returns:
            True if overdue
        """
        if self.deadline is None:
            return False
        return time.time() > self.deadline

    def get_progress_percentage(self) -> float:
        """Get progress percentage.

        Returns:
            Progress percentage
        """
        return self.progress.progress_percentage


@dataclass
class GoalParser:
    """Parser for goals from natural language.

    Features:
    - Parse goals from text
    - Extract success criteria
    - Identify priority
    - Create structured goals
    """

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _patterns: Dict[str, Any] = field(
        default_factory=lambda: {
            "goal_keywords": ["goal:", "objective:", "aim:", "target:", "purpose:"],
            "criteria_keywords": ["must", "should", "need to", "required", "criteria:"],
            "priority_high": ["critical", "urgent", "high priority", "important"],
            "priority_low": ["low priority", "when possible", "optional", "nice to have"],
        }
    )
    _goal_counter: int = 0

    def parse(
        self,
        text: str,
        default_priority: GoalPriority = GoalPriority.MEDIUM,
    ) -> Goal:
        """Parse a goal from text.

        Args:
            text: Text to parse
            default_priority: Default priority if not detected

        Returns:
            Parsed goal
        """
        with self._lock:
            self._goal_counter += 1
            goal_id = f"goal_{self._goal_counter}"

        # Extract goal name (first line or after goal keyword)
        lines = text.strip().split("\n")
        name = self._extract_name(lines)
        description = self._extract_description(lines)
        priority = self._detect_priority(text, default_priority)
        criteria = self._extract_criteria(text)

        goal = Goal(
            id=goal_id,
            name=name,
            description=description,
            priority=priority,
            success_criteria=criteria,
        )

        # Set progress tracker steps
        goal.progress.total_steps = len(criteria) if criteria else 1

        return goal

    def parse_batch(
        self,
        texts: List[str],
        default_priority: GoalPriority = GoalPriority.MEDIUM,
    ) -> List[Goal]:
        """Parse multiple goals.

        Args:
            texts: List of texts to parse
            default_priority: Default priority

        Returns:
            List of parsed goals
        """
        return [self.parse(text, default_priority) for text in texts]

    def _extract_name(self, lines: List[str]) -> str:
        """Extract goal name from lines.

        Args:
            lines: Text lines

        Returns:
            Goal name
        """
        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check for goal keywords
            lower_line = line.lower()
            for keyword in self._patterns["goal_keywords"]:
                if keyword in lower_line:
                    # Extract text after keyword
                    idx = lower_line.find(keyword)
                    return line[idx + len(keyword) :].strip()

            # Use first non-empty line as name
            return line[:100]  # Limit length

        return "Unnamed Goal"

    def _extract_description(self, lines: List[str]) -> str:
        """Extract goal description.

        Args:
            lines: Text lines

        Returns:
            Description
        """
        if len(lines) <= 1:
            return ""

        # Skip first line (name) and join rest
        return "\n".join(lines[1:]).strip()

    def _detect_priority(
        self,
        text: str,
        default: GoalPriority,
    ) -> GoalPriority:
        """Detect priority from text.

        Args:
            text: Text to analyze
            default: Default priority

        Returns:
            Detected priority
        """
        lower_text = text.lower()

        for keyword in self._patterns["priority_high"]:
            if keyword in lower_text:
                return GoalPriority.HIGH

        for keyword in self._patterns["priority_low"]:
            if keyword in lower_text:
                return GoalPriority.LOW

        return default

    def _extract_criteria(self, text: str) -> List[SuccessCriteria]:
        """Extract success criteria from text.

        Args:
            text: Text to analyze

        Returns:
            List of success criteria
        """
        criteria = []
        lines = text.split("\n")

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            lower_line = line.lower()

            # Check for criteria keywords
            for keyword in self._patterns["criteria_keywords"]:
                if keyword in lower_line:
                    criteria.append(
                        SuccessCriteria(
                            name=f"criteria_{len(criteria) + 1}",
                            description=line,
                        )
                    )
                    break

        return criteria

    def create_goal_from_spec(
        self,
        name: str,
        criteria_names: List[str],
        priority: GoalPriority = GoalPriority.MEDIUM,
    ) -> Goal:
        """Create a goal from a specification.

        Args:
            name: Goal name
            criteria_names: List of criteria names
            priority: Goal priority

        Returns:
            Created goal
        """
        with self._lock:
            self._goal_counter += 1
            goal_id = f"goal_{self._goal_counter}"

        criteria = [SuccessCriteria(name=cname, description=cname) for cname in criteria_names]

        goal = Goal(
            id=goal_id,
            name=name,
            priority=priority,
            success_criteria=criteria,
        )
        goal.progress.total_steps = len(criteria)

        return goal

    def get_stats(self) -> Dict[str, Any]:
        """Get parser statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                "goals_parsed": self._goal_counter,
            }
