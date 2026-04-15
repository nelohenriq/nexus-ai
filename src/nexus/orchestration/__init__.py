"""Orchestration Module - Agent templates, heartbeat monitoring, and task management.

This module implements Sprint 11 "Agent Orchestration" of the NEXUS Framework,
providing agent lifecycle management and orchestration capabilities.

Key Components:
- AgentTemplate: Pre-built agent configurations
- TemplateRegistry: Template management and instantiation
- HeartbeatMonitor: Agent health tracking
- TaskQueue: Priority-based task scheduling
- DaemonPoller: Background job execution
- UnifiedBackend: Single API for all LLM providers
"""

from nexus.orchestration.templates import (
    AgentTemplate,
    TemplateRegistry,
    TemplateType,
    TemplateConfig,
)
from nexus.orchestration.heartbeat import (
    HeartbeatMonitor,
    AgentHealth,
    HeartbeatStatus,
)
from nexus.orchestration.task_queue import (
    TaskQueue,
    QueuedTask,
    TaskPriority,
    TaskStatus,
)
from nexus.orchestration.daemon import (
    DaemonPoller,
    DaemonJob,
    JobStatus,
)
from nexus.orchestration.unified_backend import (
    UnifiedBackend,
    ProviderInfo,
    ModelInfo,
)

__all__ = [
    # Templates
    "AgentTemplate",
    "TemplateRegistry",
    "TemplateType",
    "TemplateConfig",
    # Heartbeat
    "HeartbeatMonitor",
    "AgentHealth",
    "HeartbeatStatus",
    # Task Queue
    "TaskQueue",
    "QueuedTask",
    "TaskPriority",
    "TaskStatus",
    # Daemon
    "DaemonPoller",
    "DaemonJob",
    "JobStatus",
    # Unified Backend
    "UnifiedBackend",
    "ProviderInfo",
    "ModelInfo",
]
