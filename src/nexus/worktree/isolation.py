"""Isolation Layer - File system and environment isolation."""

import os
import shutil
import tempfile
import threading
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import json

logger = logging.getLogger(__name__)


class IsolationType(Enum):
    """Type of isolation."""

    NONE = "none"
    FILESYSTEM = "filesystem"
    ENVIRONMENT = "environment"
    PROCESS = "process"
    FULL = "full"


@dataclass
class IsolationConfig:
    """Configuration for isolation."""

    isolation_type: IsolationType = IsolationType.FILESYSTEM
    allowed_paths: List[str] = field(default_factory=list)
    blocked_paths: List[str] = field(default_factory=list)
    allowed_env_vars: List[str] = field(default_factory=lambda: ["PATH", "HOME", "USER"])
    blocked_env_vars: List[str] = field(default_factory=list)
    temp_directory: Optional[str] = None
    clean_on_exit: bool = True


@dataclass
class IsolatedEnvironment:
    """An isolated execution environment."""

    env_id: str
    isolation_type: IsolationType
    root_path: str
    original_cwd: str
    original_env: Dict[str, str] = field(default_factory=dict)
    created_at: float = field(default_factory=lambda: 0.0)
    active: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "env_id": self.env_id,
            "isolation_type": self.isolation_type.value,
            "root_path": self.root_path,
            "original_cwd": self.original_cwd,
            "active": self.active,
            "metadata": self.metadata,
        }


class IsolationLayer:
    """Provides file system and environment isolation."""

    def __init__(self, config: Optional[IsolationConfig] = None):
        """Initialize the isolation layer."""
        self.config = config or IsolationConfig()
        self._environments: Dict[str, IsolatedEnvironment] = {}
        self._lock = threading.RLock()
        self._stats = {
            "environments_created": 0,
            "environments_cleaned": 0,
            "isolation_violations": 0,
        }

    def create_environment(
        self,
        env_id: Optional[str] = None,
        isolation_type: Optional[IsolationType] = None,
    ) -> Optional[IsolatedEnvironment]:
        """Create an isolated environment.

        Args:
            env_id: Optional environment ID
            isolation_type: Override isolation type

        Returns:
            IsolatedEnvironment if created successfully
        """
        import uuid
        import time

        if env_id is None:
            env_id = str(uuid.uuid4())[:8]

        iso_type = isolation_type or self.config.isolation_type

        try:
            # Create temporary directory for isolation
            if self.config.temp_directory:
                temp_dir = Path(self.config.temp_directory) / f"iso_{env_id}"
                temp_dir.mkdir(parents=True, exist_ok=True)
            else:
                temp_dir = Path(tempfile.mkdtemp(prefix=f"iso_{env_id}_"))

            # Capture original environment
            original_env = dict(os.environ)
            original_cwd = os.getcwd()

            env = IsolatedEnvironment(
                env_id=env_id,
                isolation_type=iso_type,
                root_path=str(temp_dir),
                original_cwd=original_cwd,
                original_env=original_env,
                created_at=time.time(),
                active=True,
            )

            with self._lock:
                self._environments[env_id] = env
                self._stats["environments_created"] += 1

            logger.info(f"Created isolated environment {env_id} at {temp_dir}")
            return env

        except Exception as e:
            logger.error(f"Failed to create isolated environment: {e}")
            return None

    def enter_environment(self, env_id: str) -> bool:
        """Enter an isolated environment.

        This changes the current working directory and
        optionally modifies the environment.

        Args:
            env_id: Environment ID to enter

        Returns:
            True if entered successfully
        """
        with self._lock:
            env = self._environments.get(env_id)
            if not env:
                return False

        try:
            # Change to isolated directory
            os.chdir(env.root_path)

            # Modify environment if needed
            if env.isolation_type in (IsolationType.ENVIRONMENT, IsolationType.FULL):
                self._apply_env_isolation(env)

            logger.debug(f"Entered environment {env_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to enter environment: {e}")
            return False

    def exit_environment(self, env_id: str) -> bool:
        """Exit an isolated environment.

        Restores original working directory and environment.

        Args:
            env_id: Environment ID to exit

        Returns:
            True if exited successfully
        """
        with self._lock:
            env = self._environments.get(env_id)
            if not env:
                return False

        try:
            # Restore original directory
            os.chdir(env.original_cwd)

            # Restore environment if needed
            if env.isolation_type in (IsolationType.ENVIRONMENT, IsolationType.FULL):
                self._restore_env(env)

            logger.debug(f"Exited environment {env_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to exit environment: {e}")
            return False

    def _apply_env_isolation(self, env: IsolatedEnvironment) -> None:
        """Apply environment isolation."""
        # Clear environment except allowed vars
        allowed = set(self.config.allowed_env_vars)
        blocked = set(self.config.blocked_env_vars)

        for key in list(os.environ.keys()):
            if key in blocked:
                del os.environ[key]
            elif key not in allowed:
                # Store and remove
                pass  # Keep for now, just block explicit ones

    def _restore_env(self, env: IsolatedEnvironment) -> None:
        """Restore original environment."""
        # This is a simplified restore
        pass

    def cleanup_environment(self, env_id: str, force: bool = False) -> bool:
        """Clean up an isolated environment.

        Args:
            env_id: Environment ID to clean up
            force: Force cleanup even if active

        Returns:
            True if cleaned up successfully
        """
        with self._lock:
            env = self._environments.get(env_id)
            if not env:
                return False

            if env.active and not force:
                logger.warning(f"Environment {env_id} is still active")
                return False

        try:
            # Remove the directory
            root_path = Path(env.root_path)
            if root_path.exists():
                shutil.rmtree(root_path, ignore_errors=True)

            with self._lock:
                del self._environments[env_id]
                self._stats["environments_cleaned"] += 1

            logger.info(f"Cleaned up environment {env_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to cleanup environment: {e}")
            return False

    def check_path_access(self, env_id: str, path: str, mode: str = "read") -> bool:
        """Check if path access is allowed in environment.

        Args:
            env_id: Environment ID
            path: Path to check
            mode: Access mode ("read", "write", "execute")

        Returns:
            True if access is allowed
        """
        with self._lock:
            env = self._environments.get(env_id)
            if not env:
                return False

        # Check blocked paths
        for blocked in self.config.blocked_paths:
            if path.startswith(blocked):
                with self._lock:
                    self._stats["isolation_violations"] += 1
                logger.warning(f"Path access blocked: {path}")
                return False

        # Check allowed paths (if specified, only these are allowed)
        if self.config.allowed_paths:
            for allowed in self.config.allowed_paths:
                if path.startswith(allowed):
                    return True
            return False

        return True

    def get_environment(self, env_id: str) -> Optional[IsolatedEnvironment]:
        """Get environment information."""
        with self._lock:
            return self._environments.get(env_id)

    def get_all_environments(self) -> List[IsolatedEnvironment]:
        """Get all environments."""
        with self._lock:
            return list(self._environments.values())

    def get_stats(self) -> Dict[str, Any]:
        """Get isolation statistics."""
        with self._lock:
            return {
                **self._stats,
                "active_environments": sum(1 for e in self._environments.values() if e.active),
                "total_environments": len(self._environments),
            }
