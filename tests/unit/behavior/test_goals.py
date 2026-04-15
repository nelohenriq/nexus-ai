"""Unit tests for Goal-Driven Execution."""

import pytest
import time

from nexus.behavior.goals import (
    Goal,
    GoalStatus,
    GoalPriority,
    SuccessCriteria,
    ProgressTracker,
    GoalParser,
)


class TestSuccessCriteria:
    """Tests for SuccessCriteria."""

    def test_defaults(self):
        """Test default values."""
        criteria = SuccessCriteria(name="test")
        assert criteria.name == "test"
        assert criteria.description == ""
        assert criteria.validator is None
        assert criteria.is_met is False
        assert criteria.evidence is None

    def test_to_dict(self):
        """Test converting to dict."""
        criteria = SuccessCriteria(
            name="test",
            description="A test criteria",
            is_met=True,
            evidence="passed",
        )
        data = criteria.to_dict()
        assert data["name"] == "test"
        assert data["description"] == "A test criteria"
        assert data["is_met"] is True
        assert data["evidence"] == "passed"

    def test_check_no_validator(self):
        """Test check without validator."""
        criteria = SuccessCriteria(name="test", is_met=True)
        result = criteria.check()
        assert result is True

    def test_check_with_validator(self):
        """Test check with validator."""

        def validator(value):
            return value > 10

        criteria = SuccessCriteria(name="test", validator=validator)
        result = criteria.check(15)
        assert result is True
        assert criteria.is_met is True
        assert criteria.checked_at is not None

    def test_check_validator_exception(self):
        """Test check when validator raises exception."""

        def validator(value):
            raise ValueError("Invalid")

        criteria = SuccessCriteria(name="test", validator=validator)
        result = criteria.check(5)
        assert result is False


class TestProgressTracker:
    """Tests for ProgressTracker."""

    def test_defaults(self):
        """Test default values."""
        tracker = ProgressTracker()
        assert tracker.total_steps == 0
        assert tracker.completed_steps == 0
        assert tracker.current_step == ""
        assert tracker.progress_percentage == 0.0

    def test_to_dict(self):
        """Test converting to dict."""
        tracker = ProgressTracker(
            total_steps=10,
            completed_steps=5,
            current_step="step_5",
        )
        data = tracker.to_dict()
        assert data["total_steps"] == 10
        assert data["completed_steps"] == 5
        assert data["current_step"] == "step_5"

    def test_add_milestone(self):
        """Test adding milestone."""
        tracker = ProgressTracker()
        tracker.add_milestone("milestone_1")
        assert len(tracker.milestones) == 1
        assert tracker.milestones[0]["name"] == "milestone_1"

    def test_add_blocker(self):
        """Test adding blocker."""
        tracker = ProgressTracker()
        tracker.add_blocker("waiting for dependency")
        assert len(tracker.blockers) == 1
        assert "waiting for dependency" in tracker.blockers

    def test_remove_blocker(self):
        """Test removing blocker."""
        tracker = ProgressTracker()
        tracker.add_blocker("blocker_1")
        tracker.add_blocker("blocker_2")

        result = tracker.remove_blocker("blocker_1")
        assert result is True
        assert len(tracker.blockers) == 1

    def test_remove_nonexistent_blocker(self):
        """Test removing nonexistent blocker."""
        tracker = ProgressTracker()
        result = tracker.remove_blocker("nonexistent")
        assert result is False

    def test_update_progress(self):
        """Test updating progress."""
        tracker = ProgressTracker(total_steps=10)
        tracker.update_progress(5)
        assert tracker.completed_steps == 5
        assert tracker.progress_percentage == 50.0

    def test_update_progress_with_total(self):
        """Test updating progress with new total."""
        tracker = ProgressTracker(total_steps=10)
        tracker.update_progress(6, total=12)
        assert tracker.total_steps == 12
        assert tracker.completed_steps == 6
        assert tracker.progress_percentage == 50.0

    def test_update_progress_capped(self):
        """Test progress is capped at total."""
        tracker = ProgressTracker(total_steps=10)
        tracker.update_progress(15)
        assert tracker.completed_steps == 10

    def test_start(self):
        """Test starting progress."""
        tracker = ProgressTracker()
        tracker.start()
        assert tracker.started_at is not None

    def test_is_blocked(self):
        """Test is_blocked check."""
        tracker = ProgressTracker()
        assert tracker.is_blocked() is False
        tracker.add_blocker("blocker")
        assert tracker.is_blocked() is True


class TestGoal:
    """Tests for Goal."""

    def test_defaults(self):
        """Test default values."""
        goal = Goal(id="goal_1", name="Test Goal")
        assert goal.id == "goal_1"
        assert goal.name == "Test Goal"
        assert goal.status == GoalStatus.PENDING
        assert goal.priority == GoalPriority.MEDIUM
        assert len(goal.success_criteria) == 0
        assert len(goal.sub_goals) == 0

    def test_to_dict(self):
        """Test converting to dict."""
        goal = Goal(
            id="goal_1",
            name="Test Goal",
            description="A test goal",
            status=GoalStatus.IN_PROGRESS,
        )
        data = goal.to_dict()
        assert data["id"] == "goal_1"
        assert data["name"] == "Test Goal"
        assert data["status"] == "in_progress"

    def test_add_criteria(self):
        """Test adding criteria."""
        goal = Goal(id="goal_1", name="Test")
        criteria = goal.add_criteria("criteria_1", "First criteria")
        assert len(goal.success_criteria) == 1
        assert criteria.name == "criteria_1"

    def test_add_sub_goal(self):
        """Test adding sub-goal."""
        goal = Goal(id="goal_1", name="Parent")
        sub = Goal(id="goal_2", name="Child")
        goal.add_sub_goal(sub)
        assert len(goal.sub_goals) == 1
        assert sub.parent_id == "goal_1"

    def test_start(self):
        """Test starting goal."""
        goal = Goal(id="goal_1", name="Test")
        goal.start()
        assert goal.status == GoalStatus.IN_PROGRESS
        assert goal.started_at is not None

    def test_complete_with_criteria(self):
        """Test completing goal with criteria."""
        goal = Goal(id="goal_1", name="Test")
        criteria = goal.add_criteria("criteria_1")
        criteria.is_met = True
        goal.progress.total_steps = 1

        result = goal.complete()
        assert result is True
        assert goal.status == GoalStatus.COMPLETED
        assert goal.completed_at is not None

    def test_complete_without_all_criteria_met(self):
        """Test completing goal when not all criteria met."""
        goal = Goal(id="goal_1", name="Test")
        goal.add_criteria("criteria_1")  # not met

        result = goal.complete()
        assert result is False
        assert goal.status == GoalStatus.PENDING

    def test_fail(self):
        """Test failing goal."""
        goal = Goal(id="goal_1", name="Test")
        goal.fail("Something went wrong")
        assert goal.status == GoalStatus.FAILED
        assert goal.metadata["failure_reason"] == "Something went wrong"

    def test_cancel(self):
        """Test cancelling goal."""
        goal = Goal(id="goal_1", name="Test")
        goal.cancel()
        assert goal.status == GoalStatus.CANCELLED

    def test_block_unblock(self):
        """Test blocking and unblocking."""
        goal = Goal(id="goal_1", name="Test")
        goal.start()
        goal.block("waiting for dependency")
        assert goal.status == GoalStatus.BLOCKED
        assert len(goal.progress.blockers) == 1

        goal.unblock()
        assert goal.status == GoalStatus.IN_PROGRESS
        assert len(goal.progress.blockers) == 0

    def test_verify(self):
        """Test verifying criteria."""
        goal = Goal(id="goal_1", name="Test")
        criteria1 = goal.add_criteria("criteria_1")
        criteria2 = goal.add_criteria("criteria_2")
        criteria1.is_met = True

        # Use a validator for criteria2 that returns True
        criteria2.validator = lambda x: True

        results = goal.verify(context="test")
        assert "criteria_1" in results
        assert "criteria_2" in results

    def test_is_complete(self):
        """Test is_complete check."""
        goal = Goal(id="goal_1", name="Test")
        assert goal.is_complete() is False
        goal.status = GoalStatus.COMPLETED
        assert goal.is_complete() is True

    def test_is_overdue(self):
        """Test is_overdue check."""
        goal = Goal(id="goal_1", name="Test")
        assert goal.is_overdue() is False

        # Set deadline in past
        goal.deadline = time.time() - 100
        assert goal.is_overdue() is True

    def test_get_progress_percentage(self):
        """Test getting progress percentage."""
        goal = Goal(id="goal_1", name="Test")
        goal.progress.progress_percentage = 75.0
        assert goal.get_progress_percentage() == 75.0


class TestGoalParser:
    """Tests for GoalParser."""

    def test_parse_simple(self):
        """Test parsing simple goal."""
        parser = GoalParser()
        goal = parser.parse("Complete the task")

        assert goal.name == "Complete the task"
        assert goal.status == GoalStatus.PENDING

    def test_parse_with_goal_keyword(self):
        """Test parsing with goal keyword."""
        parser = GoalParser()
        goal = parser.parse("Goal: Implement feature X")

        assert "Implement feature X" in goal.name

    def test_parse_with_criteria(self):
        """Test parsing with criteria keywords."""
        parser = GoalParser()
        goal = parser.parse("Goal: Build feature\nmust pass tests\nshould work correctly")

        assert len(goal.success_criteria) >= 1

    def test_detect_high_priority(self):
        """Test detecting high priority."""
        parser = GoalParser()
        goal = parser.parse("Critical: Fix the bug immediately")
        assert goal.priority == GoalPriority.HIGH

    def test_detect_low_priority(self):
        """Test detecting low priority."""
        parser = GoalParser()
        goal = parser.parse("Optional: Nice to have feature")
        assert goal.priority == GoalPriority.LOW

    def test_parse_batch(self):
        """Test parsing multiple goals."""
        parser = GoalParser()
        goals = parser.parse_batch(["Goal 1", "Goal 2", "Goal 3"])
        assert len(goals) == 3

    def test_create_goal_from_spec(self):
        """Test creating goal from specification."""
        parser = GoalParser()
        goal = parser.create_goal_from_spec(
            name="Test Goal",
            criteria_names=["criteria_1", "criteria_2"],
            priority=GoalPriority.HIGH,
        )

        assert goal.name == "Test Goal"
        assert len(goal.success_criteria) == 2
        assert goal.priority == GoalPriority.HIGH

    def test_get_stats(self):
        """Test getting statistics."""
        parser = GoalParser()
        parser.parse("Goal 1")
        parser.parse("Goal 2")

        stats = parser.get_stats()
        assert stats["goals_parsed"] == 2


class TestGoalStatus:
    """Tests for GoalStatus enum."""

    def test_values(self):
        """Test enum values."""
        assert GoalStatus.PENDING.value == "pending"
        assert GoalStatus.IN_PROGRESS.value == "in_progress"
        assert GoalStatus.BLOCKED.value == "blocked"
        assert GoalStatus.COMPLETED.value == "completed"
        assert GoalStatus.FAILED.value == "failed"
        assert GoalStatus.CANCELLED.value == "cancelled"


class TestGoalPriority:
    """Tests for GoalPriority enum."""

    def test_values(self):
        """Test enum values."""
        assert GoalPriority.CRITICAL.value == 0
        assert GoalPriority.HIGH.value == 1
        assert GoalPriority.MEDIUM.value == 2
        assert GoalPriority.LOW.value == 3

    def test_ordering(self):
        """Test priority ordering."""
        assert GoalPriority.CRITICAL.value < GoalPriority.HIGH.value
        assert GoalPriority.HIGH.value < GoalPriority.MEDIUM.value
        assert GoalPriority.MEDIUM.value < GoalPriority.LOW.value
