"""Behavior Module - Goal-driven execution, surgical changes, and ambiguity detection.

This module implements Sprint 12 "Behavior & CLI" of the NEXUS Framework,
providing intelligent behavior analysis and modification capabilities.

Key Components:
- Goal: Goal definition with success criteria and progress tracking
- GoalParser: Parse goals from natural language
- SurgicalChange: Minimal diff detection and targeted modifications
- AmbiguityDetector: Detect unclear instructions and generate clarifications
- DiffQualityGate: Change verification and approval workflow
"""

from nexus.behavior.goals import (
    Goal,
    GoalParser,
    GoalStatus,
    SuccessCriteria,
    ProgressTracker,
)
from nexus.behavior.surgical import (
    SurgicalChange,
    DiffDetector,
    ChangeImpact,
    RollbackManager,
)
from nexus.behavior.ambiguity import (
    AmbiguityDetector,
    AmbiguityType,
    ClarificationPrompt,
    ConfidenceScore,
)
from nexus.behavior.diff_gates import (
    DiffQualityGate,
    QualityCheck,
    ApprovalWorkflow,
    GateResult,
)
from nexus.behavior.caveman import (
    CavemanFilter,
    CavemanConfig,
    CavemanLevel,
    compress_text,
)

__all__ = [
    # Goals
    "Goal",
    "GoalParser",
    "GoalStatus",
    "SuccessCriteria",
    "ProgressTracker",
    # Surgical
    "SurgicalChange",
    "DiffDetector",
    "ChangeImpact",
    "RollbackManager",
    # Ambiguity
    "AmbiguityDetector",
    "AmbiguityType",
    "ClarificationPrompt",
    "ConfidenceScore",
    # Diff Gates
    "DiffQualityGate",
    "QualityCheck",
    "ApprovalWorkflow",
    "GateResult",
    # Caveman
    "CavemanFilter",
    "CavemanConfig",
    "CavemanLevel",
    "compress_text",
]
