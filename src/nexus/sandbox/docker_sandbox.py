"""Docker Sandbox - Containerized code execution with resource limits and network isolation."""

import asyncio
import json
import logging
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class ContainerStatus(Enum):
    """Status of a container."""

    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    RESTARTING = "restarting"
    EXITED = "exited"
    DEAD = "dead"
    UNKNOWN = "unknown"


class NetworkMode(Enum):
    """Network isolation mode."""

    BRIDGE = "bridge"  # Isolated bridge network
    NONE = "none"  # No network access
    CONTAINER = "container"  # Share host's network (least isolated)


@dataclass
class ResourceLimits:
    """Resource limits for container execution."""

    max_memory_mb: int = 512
    max_cpu_shares: int = 256  # Relative weight
    max_cpu_seconds: float = 60.0
    max_file_size_mb: int = 100
    max_output_size_mb: int = 10
    max_open_files: int = 128
    timeout_seconds: float = 300.0


@dataclass
class DockerSandboxConfig:
    """Configuration for Docker sandbox."""

    image: str = "python:3.11-slim"
    network_mode: NetworkMode = NetworkMode.NONE
    resources: ResourceLimits = field(default_factory=ResourceLimits)
    auto_remove: bool = True
    health_check_enabled: bool = True
    health_check_interval_seconds: float = 5.0
    health_check_timeout_seconds: float = 3.0
    readonly_rootfs: bool = True
    cap_drop_all: bool = True


@dataclass
class ContainerInfo:
    """Information about a sandbox container."""

    container_id: str
    name: str
    status: ContainerStatus
    created_at: float
    image: str
    ip_address: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "container_id": self.container_id,
            "name": self.name,
            "status": self.status.value,
            "created_at": self.created_at,
            "image": self.image,
            "ip_address": self.ip_address,
            "metadata": self.metadata,
        }


@dataclass
class ExecutionResult:
    """Result of code execution in sandbox."""

    success: bool
    output: str
    error: Optional[str] = None
    exit_code: int = 0
    duration_seconds: float = 0.0
    memory_used_mb: float = 0.0
    cpu_time_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "exit_code": self.exit_code,
            "duration_seconds": self.duration_seconds,
            "memory_used_mb": self.memory_used_mb,
            "cpu_time_seconds": self.cpu_time_seconds,
            "metadata": self.metadata,
        }


class DockerSandbox:
    """Docker-based sandbox for isolated code execution."""

    def __init__(self, config: Optional[DockerSandboxConfig] = None):
        """Initialize the Docker sandbox.

        Args:
            config: Sandbox configuration. Uses defaults if not provided.
        """
        self.config = config or DockerSandboxConfig()
        self._containers: Dict[str, ContainerInfo] = {}
        self._executions: Dict[str, ExecutionResult] = {}
        self._lock = threading.RLock()
        self._docker_available: Optional[bool] = None
        self._stats = {
            "executions": 0,
            "successful": 0,
            "failed": 0,
            "timeout": 0,
            "containers_created": 0,
            "containers_cleaned": 0,
        }

    def _check_docker_available(self) -> bool:
        """Check if Docker is available."""
        if self._docker_available is not None:
            return self._docker_available

        try:
            result = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=5,
            )
            self._docker_available = result.returncode == 0
        except (subprocess.SubprocessError, FileNotFoundError):
            self._docker_available = False

        return self._docker_available

    def _run_docker(self, *args, timeout: Optional[float] = None) -> subprocess.CompletedProcess:
        """Run a docker command.

        Args:
            *args: Arguments to docker command
            timeout: Optional timeout in seconds

        Returns:
            CompletedProcess result
        """
        cmd = ["docker"] + list(args)
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    def _generate_container_name(self) -> str:
        """Generate a unique container name."""
        suffix = str(uuid.uuid4())[:8]
        return f"nexus_sandbox_{suffix}"

    def create_container(
        self,
        code: str,
        language: str = "python",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ContainerInfo]:
        """Create a sandbox container.

        Args:
            code: Code to execute in the sandbox
            language: Programming language (python, node, etc.)
            metadata: Optional metadata to attach

        Returns:
            ContainerInfo if created successfully, None otherwise
        """
        if not self._check_docker_available():
            logger.error("Docker is not available")
            return None

        container_id = str(uuid.uuid4())[:8]
        container_name = self._generate_container_name()

        try:
            # Build the docker run command with resource limits
            cmd = [
                "docker",
                "run",
                "--rm",  # Auto-remove container when exited
                "--name",
                container_name,
                "--network",
                self.config.network_mode.value,
                "--memory",
                f"{self.config.resources.max_memory_mb}m",
                "--memory-swap",
                f"{self.config.resources.max_memory_mb}m",  # Disable swap
                "--cpu-shares",
                str(self.config.resources.max_cpu_shares),
                "--pids-limit",
                "64",
                "--ulimit",
                f"nofile={self.config.resources.max_open_files}:{self.config.resources.max_open_files}",
            ]

            # Add security options
            if self.config.readonly_rootfs:
                cmd.append("--read-only")
            if self.config.cap_drop_all:
                cmd.extend(["--cap-drop", "ALL"])
            if self.config.network_mode == NetworkMode.NONE:
                cmd.append("--network=none")

            # Add the image
            cmd.append(self.config.image)

            # Prepare the code execution command based on language
            if language == "python":
                exec_cmd = ["python", "-c", code]
            elif language == "node":
                exec_cmd = ["node", "-e", code]
            elif language == "bash":
                exec_cmd = ["bash", "-c", code]
            elif language == "ruby":
                exec_cmd = ["ruby", "-e", code]
            elif language == "go":
                # Go requires compilation, so we use go run
                exec_cmd = [
                    "sh",
                    "-c",
                    f"echo '{code}' > /tmp/main.go && cd /tmp && go run main.go",
                ]
            else:
                exec_cmd = ["sh", "-c", code]

            cmd.extend(exec_cmd)

            # Execute and get result
            start_time = time.time()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config.resources.timeout_seconds,
            )
            duration = time.time() - start_time

            # Determine status
            status = ContainerStatus.EXITED
            if result.returncode == 0:
                status = ContainerStatus.EXITED

            container_info = ContainerInfo(
                container_id=container_id,
                name=container_name,
                status=status,
                created_at=time.time(),
                image=self.config.image,
                metadata=metadata or {},
            )

            with self._lock:
                self._containers[container_id] = container_info
                self._stats["containers_created"] += 1

            logger.info(f"Created sandbox container {container_name}")
            return container_info

        except subprocess.TimeoutExpired:
            logger.error(f"Container creation timed out: {container_name}")
            return None
        except Exception as e:
            logger.error(f"Failed to create container: {e}")
            return None

    def execute(
        self,
        code: str,
        language: str = "python",
        timeout: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ExecutionResult:
        """Execute code in a sandboxed container.

        Args:
            code: Code to execute
            language: Programming language
            timeout: Execution timeout in seconds (overrides config)
            metadata: Optional metadata

        Returns:
            ExecutionResult with output and metrics
        """
        exec_timeout = timeout or self.config.resources.timeout_seconds
        exec_id = str(uuid.uuid4())[:8]
        start_time = time.time()

        with self._lock:
            self._stats["executions"] += 1

        try:
            # Build the docker command
            cmd = [
                "docker",
                "run",
                "--rm",
                "--network",
                self.config.network_mode.value,
                "--memory",
                f"{self.config.resources.max_memory_mb}m",
                "--memory-swap",
                f"{self.config.resources.max_memory_mb}m",
                "--cpu-shares",
                str(self.config.resources.max_cpu_shares),
                "--pids-limit",
                "64",
                "--ulimit",
                f"nofile={self.config.resources.max_open_files}:{self.config.resources.max_open_files}",
            ]

            if self.config.readonly_rootfs:
                cmd.append("--read-only")
            if self.config.cap_drop_all:
                cmd.extend(["--cap-drop", "ALL"])
            if self.config.network_mode == NetworkMode.NONE:
                cmd.append("--network=none")

            cmd.append(self.config.image)

            # Prepare execution command
            if language == "python":
                exec_cmd = ["python", "-c", code]
            elif language == "node":
                exec_cmd = ["node", "-e", code]
            elif language == "bash":
                exec_cmd = ["bash", "-c", code]
            elif language == "ruby":
                exec_cmd = ["ruby", "-e", code]
            elif language == "go":
                exec_cmd = [
                    "sh",
                    "-c",
                    f"echo '{code}' > /tmp/main.go && cd /tmp && go run main.go",
                ]
            else:
                exec_cmd = ["sh", "-c", code]

            cmd.extend(exec_cmd)

            # Execute
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=exec_timeout,
            )

            duration = time.time() - start_time
            success = result.returncode == 0

            execution_result = ExecutionResult(
                success=success,
                output=result.stdout,
                error=result.stderr if result.stderr else None,
                exit_code=result.returncode,
                duration_seconds=duration,
                metadata=metadata or {},
            )

            with self._lock:
                self._executions[exec_id] = execution_result
                if success:
                    self._stats["successful"] += 1
                else:
                    self._stats["failed"] += 1

            return execution_result

        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            execution_result = ExecutionResult(
                success=False,
                output="",
                error=f"Execution timed out after {exec_timeout} seconds",
                exit_code=-1,
                duration_seconds=duration,
                metadata=metadata or {},
            )

            with self._lock:
                self._executions[exec_id] = execution_result
                self._stats["timeout"] += 1
                self._stats["failed"] += 1

            logger.warning(f"Execution timed out: {exec_id}")
            return execution_result

        except Exception as e:
            duration = time.time() - start_time
            execution_result = ExecutionResult(
                success=False,
                output="",
                error=str(e),
                exit_code=-1,
                duration_seconds=duration,
                metadata=metadata or {},
            )

            with self._lock:
                self._executions[exec_id] = execution_result
                self._stats["failed"] += 1

            logger.error(f"Execution failed: {e}")
            return execution_result

    async def execute_async(
        self,
        code: str,
        language: str = "python",
        timeout: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ExecutionResult:
        """Async version of execute.

        Args:
            code: Code to execute
            language: Programming language
            timeout: Execution timeout in seconds
            metadata: Optional metadata

        Returns:
            ExecutionResult with output and metrics
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.execute(code, language, timeout, metadata),
        )

    def get_container(self, container_id: str) -> Optional[ContainerInfo]:
        """Get container information.

        Args:
            container_id: Container ID

        Returns:
            ContainerInfo if found
        """
        with self._lock:
            return self._containers.get(container_id)

    def get_execution(self, execution_id: str) -> Optional[ExecutionResult]:
        """Get execution result.

        Args:
            execution_id: Execution ID

        Returns:
            ExecutionResult if found
        """
        with self._lock:
            return self._executions.get(execution_id)

    def get_all_containers(self) -> List[ContainerInfo]:
        """Get all containers.

        Returns:
            List of ContainerInfo
        """
        with self._lock:
            return list(self._containers.values())

    def get_stats(self) -> Dict[str, Any]:
        """Get sandbox statistics.

        Returns:
            Dictionary of statistics
        """
        with self._lock:
            return {
                **self._stats,
                "active_containers": len(self._containers),
                "total_executions": len(self._executions),
                "docker_available": self._docker_available,
            }

    def cleanup_container(self, container_id: str) -> bool:
        """Clean up a container.

        Args:
            container_id: Container ID to clean up

        Returns:
            True if cleaned up successfully
        """
        with self._lock:
            container = self._containers.get(container_id)
            if not container:
                return False

        try:
            # Stop and remove the container
            subprocess.run(
                ["docker", "rm", "-f", container.name],
                capture_output=True,
                timeout=10,
            )

            with self._lock:
                del self._containers[container_id]
                self._stats["containers_cleaned"] += 1

            logger.info(f"Cleaned up container {container.name}")
            return True

        except subprocess.SubprocessError as e:
            logger.error(f"Failed to clean up container: {e}")
            return False

    def cleanup_all(self) -> int:
        """Clean up all containers.

        Returns:
            Number of containers cleaned up
        """
        with self._lock:
            container_ids = list(self._containers.keys())

        cleaned = 0
        for container_id in container_ids:
            if self.cleanup_container(container_id):
                cleaned += 1

        return cleaned

    def get_docker_version(self) -> Optional[str]:
        """Get Docker version.

        Returns:
            Docker version string or None if unavailable
        """
        if not self._check_docker_available():
            return None

        try:
            result = self._run_docker("--version")
            if result.returncode == 0:
                return result.stdout.strip()
        except subprocess.SubprocessError:
            pass

        return None

    def list_docker_images(self) -> List[str]:
        """List available Docker images.

        Returns:
            List of image names
        """
        if not self._check_docker_available():
            return []

        try:
            result = self._run_docker("images", "--format", "{{.Repository}}:{{.Tag}}")
            if result.returncode == 0:
                return [line.strip() for line in result.stdout.strip().split("\n") if line.strip()]
        except subprocess.SubprocessError:
            pass

        return []
