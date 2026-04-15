"""Worktree Module - Git worktree isolation for parallel agent execution."""

from nexus.worktree.manager import (
    WorktreeManager,
    WorktreeConfig,
    WorktreeInfo,
    WorktreeStatus,
)
from nexus.worktree.isolation import (
    IsolationLayer,
    IsolationConfig,
    IsolationType,
    IsolatedEnvironment,
)
from nexus.worktree.parallel import (
    ParallelExecutor,
    ParallelConfig,
    TaskDistribution,
    MergeResult,
)
from nexus.worktree.safety import (
    SafetyVerifier,
    SafetyConfig,
    SafetyLevel,
    AuditLog,
    AuditEntry,
)

__all__ = [
    # Manager
    "WorktreeManager",
    "WorktreeConfig",
    "WorktreeInfo",
    "WorktreeStatus",
    # Isolation
    "IsolationLayer",
    "IsolationConfig",
    "IsolationType",
    "IsolatedEnvironment",
    # Parallel
    "ParallelExecutor",
    "ParallelConfig",
    "TaskDistribution",
    "MergeResult",
    # Safety
    "SafetyVerifier",
    "SafetyConfig",
    "SafetyLevel",
    "AuditLog",
    "AuditEntry",
]
