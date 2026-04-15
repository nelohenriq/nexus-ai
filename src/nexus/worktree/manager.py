"""Worktree Manager - Git worktree lifecycle management."""

import os
import subprocess
import shutil
import time
import threading
import logging
import uuid
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)


class WorktreeStatus(Enum):
    """Status of a worktree."""

    CREATING = "creating"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CLEANING = "cleaning"


@dataclass
class WorktreeConfig:
    """Configuration for worktree manager."""

    base_directory: str = ".worktrees"
    auto_cleanup: bool = True
    cleanup_on_success: bool = True
    cleanup_on_failure: bool = True
    max_worktrees: int = 10
    branch_prefix: str = "agent/"
    timeout_seconds: float = 3600.0


@dataclass
class WorktreeInfo:
    """Information about a worktree."""

    worktree_id: str
    path: str
    branch: str
    status: WorktreeStatus
    created_at: float
    agent_id: Optional[str] = None
    task_id: Optional[str] = None
    parent_branch: str = "main"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "worktree_id": self.worktree_id,
            "path": self.path,
            "branch": self.branch,
            "status": self.status.value,
            "created_at": self.created_at,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "parent_branch": self.parent_branch,
            "metadata": self.metadata,
        }


class WorktreeManager:
    """Manages git worktrees for isolated agent execution."""

    def __init__(self, config: Optional[WorktreeConfig] = None):
        """Initialize the worktree manager."""
        self.config = config or WorktreeConfig()
        self._worktrees: Dict[str, WorktreeInfo] = {}
        self._lock = threading.RLock()
        self._stats = {
            "worktrees_created": 0,
            "worktrees_cleaned": 0,
            "failed_creations": 0,
            "failed_cleanups": 0,
        }
        self._repo_root: Optional[str] = None

    def _run_git(self, *args, cwd: Optional[str] = None) -> subprocess.CompletedProcess:
        """Run a git command."""
        cmd = ["git"] + list(args)
        result = subprocess.run(
            cmd,
            cwd=cwd or self._repo_root,
            capture_output=True,
            text=True,
        )
        return result

    def _find_repo_root(self) -> Optional[str]:
        """Find the git repository root."""
        try:
            result = self._run_git("rev-parse", "--show-toplevel")
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def initialize(self) -> bool:
        """Initialize the worktree manager."""
        self._repo_root = self._find_repo_root()
        if not self._repo_root:
            logger.error("Not in a git repository")
            return False

        # Ensure base directory exists (outside repo)
        base_path = Path(self._repo_root).parent / self.config.base_directory
        base_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"Worktree manager initialized, base: {base_path}")
        return True

    def create_worktree(
        self,
        agent_id: str,
        task_id: Optional[str] = None,
        branch_name: Optional[str] = None,
        parent_branch: str = "main",
    ) -> Optional[WorktreeInfo]:
        """Create a new worktree for an agent.

        Args:
            agent_id: ID of the agent
            task_id: Optional task ID
            branch_name: Optional custom branch name
            parent_branch: Parent branch to branch from

        Returns:
            WorktreeInfo if created successfully
        """
        if not self._repo_root:
            logger.error("Manager not initialized")
            return None

        with self._lock:
            # Check max worktrees limit
            active_count = sum(
                1
                for w in self._worktrees.values()
                if w.status in (WorktreeStatus.CREATING, WorktreeStatus.ACTIVE)
            )
            if active_count >= self.config.max_worktrees:
                logger.error(f"Max worktrees limit reached: {self.config.max_worktrees}")
                return None

        # Generate worktree ID
        worktree_id = str(uuid.uuid4())[:8]

        # Generate branch name
        if branch_name:
            branch = branch_name
        else:
            branch = f"{self.config.branch_prefix}{agent_id}-{worktree_id}"

        # Create worktree path
        base_path = Path(self._repo_root).parent / self.config.base_directory
        worktree_path = base_path / f"wt_{worktree_id}"

        with self._lock:
            self._stats["worktrees_created"] += 1

        # Create the worktree
        try:
            # Create new branch and worktree
            result = self._run_git(
                "worktree",
                "add",
                "-b",
                branch,
                str(worktree_path),
                parent_branch,
            )

            if result.returncode != 0:
                logger.error(f"Failed to create worktree: {result.stderr}")
                with self._lock:
                    self._stats["failed_creations"] += 1
                return None

            # Create worktree info
            info = WorktreeInfo(
                worktree_id=worktree_id,
                path=str(worktree_path),
                branch=branch,
                status=WorktreeStatus.ACTIVE,
                created_at=time.time(),
                agent_id=agent_id,
                task_id=task_id,
                parent_branch=parent_branch,
            )

            with self._lock:
                self._worktrees[worktree_id] = info

            logger.info(f"Created worktree {worktree_id} at {worktree_path}")
            return info

        except Exception as e:
            logger.error(f"Failed to create worktree: {e}")
            with self._lock:
                self._stats["failed_creations"] += 1
            return None

    def get_worktree(self, worktree_id: str) -> Optional[WorktreeInfo]:
        """Get worktree information."""
        with self._lock:
            return self._worktrees.get(worktree_id)

    def get_worktree_by_agent(self, agent_id: str) -> Optional[WorktreeInfo]:
        """Get worktree for an agent."""
        with self._lock:
            for info in self._worktrees.values():
                if info.agent_id == agent_id:
                    return info
        return None

    def get_all_worktrees(self, status: Optional[WorktreeStatus] = None) -> List[WorktreeInfo]:
        """Get all worktrees, optionally filtered by status."""
        with self._lock:
            if status:
                return [w for w in self._worktrees.values() if w.status == status]
            return list(self._worktrees.values())

    def update_status(self, worktree_id: str, status: WorktreeStatus) -> bool:
        """Update worktree status."""
        with self._lock:
            if worktree_id not in self._worktrees:
                return False
            self._worktrees[worktree_id].status = status
            return True

    def cleanup_worktree(self, worktree_id: str, force: bool = False) -> bool:
        """Clean up a worktree.

        Args:
            worktree_id: ID of the worktree to clean up
            force: Force cleanup even if not completed

        Returns:
            True if cleanup successful
        """
        with self._lock:
            info = self._worktrees.get(worktree_id)
            if not info:
                return False

            # Check status unless forced
            if not force and info.status == WorktreeStatus.ACTIVE:
                logger.warning(f"Worktree {worktree_id} is still active")
                return False

            info.status = WorktreeStatus.CLEANING

        try:
            # Remove worktree
            result = self._run_git("worktree", "remove", info.path, "--force")

            if result.returncode != 0:
                logger.error(f"Failed to remove worktree: {result.stderr}")

            # Delete branch
            result = self._run_git("branch", "-D", info.branch)

            # Remove directory if it still exists
            path = Path(info.path)
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)

            with self._lock:
                del self._worktrees[worktree_id]
                self._stats["worktrees_cleaned"] += 1

            logger.info(f"Cleaned up worktree {worktree_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to cleanup worktree: {e}")
            with self._lock:
                self._stats["failed_cleanups"] += 1
            return False

    def cleanup_all(self, force: bool = False) -> int:
        """Clean up all worktrees."""
        cleaned = 0
        worktree_ids = list(self._worktrees.keys())

        for worktree_id in worktree_ids:
            if self.cleanup_worktree(worktree_id, force=force):
                cleaned += 1

        return cleaned

    def cleanup_completed(self) -> int:
        """Clean up all completed worktrees."""
        cleaned = 0
        with self._lock:
            completed_ids = [
                wt_id
                for wt_id, info in self._worktrees.items()
                if info.status in (WorktreeStatus.COMPLETED, WorktreeStatus.FAILED)
            ]

        for worktree_id in completed_ids:
            if self.cleanup_worktree(worktree_id):
                cleaned += 1

        return cleaned

    def get_stats(self) -> Dict[str, Any]:
        """Get manager statistics."""
        with self._lock:
            return {
                **self._stats,
                "active_worktrees": sum(
                    1 for w in self._worktrees.values() if w.status == WorktreeStatus.ACTIVE
                ),
                "total_worktrees": len(self._worktrees),
            }

    def prune(self) -> None:
        """Prune stale worktree references."""
        self._run_git("worktree", "prune")

    def list_remote_worktrees(self) -> List[Dict[str, str]]:
        """List all worktrees known to git."""
        result = self._run_git("worktree", "list", "--porcelain")
        if result.returncode != 0:
            return []

        worktrees = []
        current = {}
        for line in result.stdout.split("\n"):
            if line.startswith("worktree "):
                if current:
                    worktrees.append(current)
                current = {"path": line[9:]}
            elif line.startswith("HEAD "):
                current["head"] = line[5:]
            elif line.startswith("branch "):
                current["branch"] = line[7:]

        if current:
            worktrees.append(current)

        return worktrees
