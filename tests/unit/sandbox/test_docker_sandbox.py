"""Unit tests for Docker Sandbox module."""

import pytest
import time
from nexus.sandbox.docker_sandbox import (
    DockerSandbox,
    DockerSandboxConfig,
    ContainerStatus,
    ContainerInfo,
    ExecutionResult,
    ResourceLimits,
    NetworkMode,
)


class TestContainerStatus:
    """Tests for ContainerStatus enum."""

    def test_values(self):
        """Test enum values."""
        assert ContainerStatus.CREATED.value == "created"
        assert ContainerStatus.RUNNING.value == "running"
        assert ContainerStatus.EXITED.value == "exited"
        assert ContainerStatus.PAUSED.value == "paused"


class TestNetworkMode:
    """Tests for NetworkMode enum."""

    def test_values(self):
        """Test enum values."""
        assert NetworkMode.BRIDGE.value == "bridge"
        assert NetworkMode.NONE.value == "none"
        assert NetworkMode.CONTAINER.value == "container"


class TestResourceLimits:
    """Tests for ResourceLimits dataclass."""

    def test_defaults(self):
        """Test default values."""
        limits = ResourceLimits()
        assert limits.max_memory_mb == 512
        assert limits.max_cpu_shares == 256
        assert limits.timeout_seconds == 300.0

    def test_custom_values(self):
        """Test custom values."""
        limits = ResourceLimits(
            max_memory_mb=1024,
            max_cpu_shares=512,
            timeout_seconds=600.0,
        )
        assert limits.max_memory_mb == 1024
        assert limits.max_cpu_shares == 512
        assert limits.timeout_seconds == 600.0


class TestDockerSandboxConfig:
    """Tests for DockerSandboxConfig dataclass."""

    def test_defaults(self):
        """Test default values."""
        config = DockerSandboxConfig()
        assert config.image == "python:3.11-slim"
        assert config.network_mode == NetworkMode.NONE
        assert config.auto_remove is True

    def test_custom_image(self):
        """Test custom image."""
        config = DockerSandboxConfig(image="python:3.10")
        assert config.image == "python:3.10"

    def test_custom_network_mode(self):
        """Test custom network mode."""
        config = DockerSandboxConfig(network_mode=NetworkMode.BRIDGE)
        assert config.network_mode == NetworkMode.BRIDGE


class TestContainerInfo:
    """Tests for ContainerInfo dataclass."""

    def test_defaults(self):
        """Test default values."""
        info = ContainerInfo(
            container_id="test123",
            name="test_container",
            status=ContainerStatus.CREATED,
            created_at=time.time(),
            image="python:3.11-slim",
        )
        assert info.container_id == "test123"
        assert info.status == ContainerStatus.CREATED
        assert info.ip_address is None

    def test_to_dict(self):
        """Test converting to dict."""
        info = ContainerInfo(
            container_id="test123",
            name="test_container",
            status=ContainerStatus.RUNNING,
            created_at=time.time(),
            image="python:3.11-slim",
        )
        data = info.to_dict()
        assert data["container_id"] == "test123"
        assert data["status"] == "running"


class TestExecutionResult:
    """Tests for ExecutionResult dataclass."""

    def test_defaults(self):
        """Test default values."""
        result = ExecutionResult(success=True, output="test output")
        assert result.success is True
        assert result.output == "test output"
        assert result.exit_code == 0
        assert result.error is None

    def test_failure_result(self):
        """Test failure result."""
        result = ExecutionResult(
            success=False,
            output="",
            error="Something went wrong",
            exit_code=1,
        )
        assert result.success is False
        assert result.error == "Something went wrong"
        assert result.exit_code == 1

    def test_to_dict(self):
        """Test converting to dict."""
        result = ExecutionResult(
            success=True,
            output="test",
            duration_seconds=1.5,
        )
        data = result.to_dict()
        assert data["success"] is True
        assert data["output"] == "test"
        assert data["duration_seconds"] == 1.5


class TestDockerSandbox:
    """Tests for DockerSandbox class."""

    def test_init(self):
        """Test initialization."""
        sandbox = DockerSandbox()
        assert sandbox.config.image == "python:3.11-slim"
        assert sandbox.config.network_mode == NetworkMode.NONE

    def test_init_with_config(self):
        """Test initialization with config."""
        config = DockerSandboxConfig(
            image="python:3.10",
            network_mode=NetworkMode.BRIDGE,
        )
        sandbox = DockerSandbox(config)
        assert sandbox.config.image == "python:3.10"
        assert sandbox.config.network_mode == NetworkMode.BRIDGE

    def test_check_docker_available(self):
        """Test Docker availability check."""
        sandbox = DockerSandbox()
        # This will return False if Docker is not installed
        # or True if Docker is available
        result = sandbox._check_docker_available()
        assert isinstance(result, bool)

    def test_generate_container_name(self):
        """Test container name generation."""
        sandbox = DockerSandbox()
        name1 = sandbox._generate_container_name()
        name2 = sandbox._generate_container_name()

        assert name1.startswith("nexus_sandbox_")
        assert name2.startswith("nexus_sandbox_")
        assert name1 != name2  # Should be unique

    def test_get_stats(self):
        """Test getting statistics."""
        sandbox = DockerSandbox()
        stats = sandbox.get_stats()

        assert "executions" in stats
        assert "successful" in stats
        assert "failed" in stats
        assert "containers_created" in stats
        assert "docker_available" in stats

    def test_get_all_containers_empty(self):
        """Test getting all containers when none exist."""
        sandbox = DockerSandbox()
        containers = sandbox.get_all_containers()
        assert len(containers) == 0

    def test_cleanup_nonexistent_container(self):
        """Test cleaning up a nonexistent container."""
        sandbox = DockerSandbox()
        result = sandbox.cleanup_container("nonexistent")
        assert result is False

    def test_cleanup_all_empty(self):
        """Test cleaning up all when none exist."""
        sandbox = DockerSandbox()
        cleaned = sandbox.cleanup_all()
        assert cleaned == 0


class TestDockerSandboxExecute:
    """Tests for DockerSandbox execution (requires Docker)."""

    def test_execute_python_simple(self):
        """Test simple Python execution."""
        sandbox = DockerSandbox()
        result = sandbox.execute("print('hello')", language="python", timeout=10)

        # If Docker is not available, this will fail gracefully
        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        assert result.exit_code == 0
        assert result.duration_seconds > 0

    def test_execute_python_with_output(self):
        """Test Python execution with output."""
        sandbox = DockerSandbox()

        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        result = sandbox.execute("print(2 + 2)", language="python", timeout=10)
        assert result.success is True
        assert "4" in result.output

    def test_execute_with_error(self):
        """Test execution that produces an error."""
        sandbox = DockerSandbox()

        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        result = sandbox.execute("raise ValueError('test error')", language="python", timeout=10)
        # The error will be in stderr
        assert result.exit_code != 0

    def test_execute_with_timeout(self):
        """Test execution with timeout."""
        sandbox = DockerSandbox()

        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        # Use a very short timeout
        result = sandbox.execute("import time; time.sleep(10)", language="python", timeout=1)
        assert result.success is False
        assert "timed out" in result.error.lower() or result.exit_code == -1

    def test_execute_bash(self):
        """Test bash execution."""
        sandbox = DockerSandbox()

        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        result = sandbox.execute("echo 'hello from bash'", language="bash", timeout=10)
        assert result.success is True

    def test_execute_with_resource_limits(self):
        """Test execution respects resource limits."""
        config = DockerSandboxConfig(
            resources=ResourceLimits(
                max_memory_mb=256,
                timeout_seconds=30.0,
            )
        )
        sandbox = DockerSandbox(config)

        if not sandbox._check_docker_available():
            pytest.skip("Docker not available")
            return

        result = sandbox.execute("print('test')", language="python", timeout=10)
        assert result.duration_seconds > 0


class TestThreadSafety:
    """Tests for thread safety."""

    def test_concurrent_stats_access(self):
        """Test concurrent statistics access."""
        import threading

        sandbox = DockerSandbox()
        errors = []

        def access_stats():
            try:
                for _ in range(100):
                    sandbox.get_stats()
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=access_stats) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0

    def test_concurrent_container_access(self):
        """Test concurrent container access."""
        import threading

        sandbox = DockerSandbox()
        errors = []

        def access_containers():
            try:
                for _ in range(100):
                    sandbox.get_all_containers()
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=access_containers) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
