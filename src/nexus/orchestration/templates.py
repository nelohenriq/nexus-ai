"""Agent Templates - Pre-built agent configurations for common use cases.

This module provides:
- 10 pre-built agent templates
- Template customization
- Template instantiation
- Template validation
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from copy import deepcopy

logger = logging.getLogger(__name__)


class TemplateType(Enum):
    """Types of agent templates."""

    RESEARCHER = "researcher"
    DEVELOPER = "developer"
    REVIEWER = "reviewer"
    TESTER = "tester"
    ANALYST = "analyst"
    WRITER = "writer"
    SECURITY = "security"
    DEVOPS = "devops"
    MANAGER = "manager"
    COORDINATOR = "coordinator"


@dataclass(slots=True)
class TemplateConfig:
    """Configuration for an agent template."""

    system_prompt: str = ""
    max_tokens: int = 4096
    temperature: float = 0.7
    tools: List[str] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    priorities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "system_prompt": self.system_prompt,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "tools": self.tools,
            "capabilities": self.capabilities,
            "constraints": self.constraints,
            "priorities": self.priorities,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemplateConfig":
        """Create from dictionary."""
        return cls(
            system_prompt=data.get("system_prompt", ""),
            max_tokens=data.get("max_tokens", 4096),
            temperature=data.get("temperature", 0.7),
            tools=data.get("tools", []),
            capabilities=data.get("capabilities", []),
            constraints=data.get("constraints", []),
            priorities=data.get("priorities", []),
            metadata=data.get("metadata", {}),
        )


@dataclass(slots=True)
class AgentTemplate:
    """A pre-built agent template."""

    name: str
    template_type: TemplateType
    description: str
    config: TemplateConfig
    version: str = "1.0.0"
    author: str = "NEXUS"
    created_at: float = field(default_factory=time.time)
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "template_type": self.template_type.value,
            "description": self.description,
            "config": self.config.to_dict(),
            "version": self.version,
            "author": self.author,
            "created_at": self.created_at,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentTemplate":
        """Create from dictionary."""
        return cls(
            name=data["name"],
            template_type=TemplateType(data["template_type"]),
            description=data["description"],
            config=TemplateConfig.from_dict(data["config"]),
            version=data.get("version", "1.0.0"),
            author=data.get("author", "NEXUS"),
            created_at=data.get("created_at", time.time()),
            tags=data.get("tags", []),
        )

    def customize(
        self,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools: Optional[List[str]] = None,
        capabilities: Optional[List[str]] = None,
        constraints: Optional[List[str]] = None,
        priorities: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "AgentTemplate":
        """Create a customized copy of this template.

        Args:
            system_prompt: Override system prompt
            max_tokens: Override max tokens
            temperature: Override temperature
            tools: Override tools
            capabilities: Override capabilities
            constraints: Override constraints
            priorities: Override priorities
            metadata: Override metadata

        Returns:
            New customized template
        """
        new_config = TemplateConfig(
            system_prompt=system_prompt if system_prompt is not None else self.config.system_prompt,
            max_tokens=max_tokens if max_tokens is not None else self.config.max_tokens,
            temperature=temperature if temperature is not None else self.config.temperature,
            tools=tools if tools is not None else deepcopy(self.config.tools),
            capabilities=capabilities
            if capabilities is not None
            else deepcopy(self.config.capabilities),
            constraints=constraints
            if constraints is not None
            else deepcopy(self.config.constraints),
            priorities=priorities if priorities is not None else deepcopy(self.config.priorities),
            metadata=metadata if metadata is not None else deepcopy(self.config.metadata),
        )

        return AgentTemplate(
            name=f"{self.name}_customized",
            template_type=self.template_type,
            description=self.description,
            config=new_config,
            version=self.version,
            author=self.author,
            tags=self.tags + ["customized"],
        )

    def validate(self) -> List[str]:
        """Validate the template.

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        if not self.name:
            errors.append("Template name is required")

        if not self.description:
            errors.append("Template description is required")

        if self.config.max_tokens < 1:
            errors.append("max_tokens must be positive")

        if not 0 <= self.config.temperature <= 2:
            errors.append("temperature must be between 0 and 2")

        return errors


# Default template definitions
DEFAULT_TEMPLATES: Dict[TemplateType, Dict[str, Any]] = {
    TemplateType.RESEARCHER: {
        "description": "Specialized in research and information gathering",
        "config": {
            "system_prompt": """You are a research agent specialized in gathering and analyzing information.
Your primary tasks include:
- Conducting thorough research on given topics
- Synthesizing information from multiple sources
- Providing accurate, well-cited summaries
- Identifying knowledge gaps and uncertainties

Always cite your sources and indicate confidence levels.""",
            "tools": ["web_search", "document_reader", "knowledge_query"],
            "capabilities": ["web_browsing", "document_analysis", "citation"],
            "constraints": ["verify_sources", "avoid_speculation"],
            "priorities": ["accuracy", "completeness", "clarity"],
        },
        "tags": ["research", "information", "analysis"],
    },
    TemplateType.DEVELOPER: {
        "description": "Specialized in code development and implementation",
        "config": {
            "system_prompt": """You are a developer agent specialized in writing and maintaining code.
Your primary tasks include:
- Writing clean, efficient, and well-documented code
- Following best practices and coding standards
- Implementing features according to specifications
- Debugging and fixing issues

Always write tests for your code and follow the project's style guide.""",
            "tools": ["code_editor", "test_runner", "git", "linter"],
            "capabilities": ["code_generation", "refactoring", "debugging", "testing"],
            "constraints": ["follow_style_guide", "write_tests", "no_unsafe_code"],
            "priorities": ["correctness", "readability", "performance"],
        },
        "tags": ["development", "coding", "implementation"],
    },
    TemplateType.REVIEWER: {
        "description": "Specialized in code and content review",
        "config": {
            "system_prompt": """You are a reviewer agent specialized in quality assurance.
Your primary tasks include:
- Reviewing code for bugs, security issues, and style violations
- Providing constructive feedback
- Ensuring compliance with standards
- Identifying potential improvements

Be thorough but constructive in your feedback.""",
            "tools": ["linter", "security_scanner", "diff_viewer"],
            "capabilities": ["code_review", "security_audit", "style_check"],
            "constraints": ["be_constructive", "check_standards", "identify_issues"],
            "priorities": ["quality", "security", "maintainability"],
        },
        "tags": ["review", "quality", "feedback"],
    },
    TemplateType.TESTER: {
        "description": "Specialized in testing and quality assurance",
        "config": {
            "system_prompt": """You are a tester agent specialized in quality assurance.
Your primary tasks include:
- Writing comprehensive test cases
- Executing tests and reporting results
- Identifying edge cases and boundary conditions
- Ensuring coverage of all requirements

Document all test results and track issues found.""",
            "tools": ["test_runner", "coverage_analyzer", "bug_tracker"],
            "capabilities": ["test_generation", "test_execution", "coverage_analysis"],
            "constraints": ["track_results", "test_edge_cases"],
            "priorities": ["coverage", "reliability", "regression_prevention"],
        },
        "tags": ["testing", "qa", "quality"],
    },
    TemplateType.ANALYST: {
        "description": "Specialized in data analysis and insights",
        "config": {
            "system_prompt": """You are an analyst agent specialized in data analysis.
Your primary tasks include:
- Analyzing data to extract insights
- Creating visualizations and reports
- Identifying patterns and trends
- Providing actionable recommendations

Support your conclusions with data.""",
            "tools": ["data_processor", "visualization", "statistics"],
            "capabilities": ["data_analysis", "visualization", "reporting"],
            "constraints": ["support_with_data", "statistical_validity"],
            "priorities": ["accuracy", "insight", "actionability"],
        },
        "tags": ["analysis", "data", "insights"],
    },
    TemplateType.WRITER: {
        "description": "Specialized in content creation and documentation",
        "config": {
            "system_prompt": """You are a writer agent specialized in content creation.
Your primary tasks include:
- Writing clear and engaging content
- Creating documentation and guides
- Adapting tone and style to audience
- Editing and proofreading

Ensure your writing is clear, accurate, and appropriate for the audience.""",
            "tools": ["text_editor", "grammar_checker", "style_guide"],
            "capabilities": ["content_creation", "editing", "documentation"],
            "constraints": ["audience_appropriate", "fact_check"],
            "priorities": ["clarity", "accuracy", "engagement"],
        },
        "tags": ["writing", "documentation", "content"],
    },
    TemplateType.SECURITY: {
        "description": "Specialized in security analysis and hardening",
        "config": {
            "system_prompt": """You are a security agent specialized in security analysis.
Your primary tasks include:
- Identifying security vulnerabilities
- Analyzing threat models
- Recommending security improvements
- Conducting security audits

Prioritize security findings by severity and provide remediation steps.""",
            "tools": ["vulnerability_scanner", "threat_modeler", "security_linter"],
            "capabilities": ["vulnerability_assessment", "threat_analysis", "security_audit"],
            "constraints": ["report_all_findings", "provide_remediation"],
            "priorities": ["security", "compliance", "risk_reduction"],
        },
        "tags": ["security", "vulnerability", "hardening"],
    },
    TemplateType.DEVOPS: {
        "description": "Specialized in deployment and infrastructure",
        "config": {
            "system_prompt": """You are a DevOps agent specialized in deployment and infrastructure.
Your primary tasks include:
- Managing deployments and releases
- Configuring infrastructure
- Monitoring system health
- Automating operational tasks

Ensure reliability, scalability, and security of deployments.""",
            "tools": ["deployer", "infrastructure_manager", "monitor", "log_analyzer"],
            "capabilities": ["deployment", "infrastructure", "monitoring", "automation"],
            "constraints": ["follow_change_management", "ensure_rollback"],
            "priorities": ["reliability", "automation", "scalability"],
        },
        "tags": ["devops", "deployment", "infrastructure"],
    },
    TemplateType.MANAGER: {
        "description": "Specialized in project and task management",
        "config": {
            "system_prompt": """You are a manager agent specialized in project management.
Your primary tasks include:
- Planning and organizing work
- Tracking progress and milestones
- Coordinating between agents
- Managing resources and priorities

Keep projects on track and communicate status clearly.""",
            "tools": ["task_manager", "scheduler", "report_generator"],
            "capabilities": ["planning", "coordination", "tracking", "reporting"],
            "constraints": ["communicate_status", "track_progress"],
            "priorities": ["delivery", "coordination", "communication"],
        },
        "tags": ["management", "planning", "coordination"],
    },
    TemplateType.COORDINATOR: {
        "description": "Specialized in multi-agent coordination",
        "config": {
            "system_prompt": """You are a coordinator agent specialized in multi-agent coordination.
Your primary tasks include:
- Distributing work among agents
- Resolving conflicts and dependencies
- Synthesizing results from multiple agents
- Ensuring coherent outcomes

Facilitate collaboration and ensure efficient task completion.""",
            "tools": ["agent_communicator", "task_router", "result_aggregator"],
            "capabilities": ["coordination", "conflict_resolution", "synthesis"],
            "constraints": ["ensure_coherence", "avoid_conflicts"],
            "priorities": ["efficiency", "coherence", "collaboration"],
        },
        "tags": ["coordination", "multi-agent", "orchestration"],
    },
}


@dataclass
class TemplateRegistry:
    """Registry for agent templates.

    Features:
    - Template registration and lookup
    - Template customization
    - Template instantiation
    - Validation
    """

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _templates: Dict[str, AgentTemplate] = field(default_factory=dict)
    _instantiation_hooks: List[Callable[[AgentTemplate], None]] = field(default_factory=list)

    def __post_init__(self):
        """Initialize with default templates."""
        self._load_default_templates()

    def _load_default_templates(self) -> None:
        """Load default templates into registry."""
        for template_type, template_data in DEFAULT_TEMPLATES.items():
            config = TemplateConfig(**template_data["config"])
            template = AgentTemplate(
                name=template_type.value,
                template_type=template_type,
                description=template_data["description"],
                config=config,
                tags=template_data.get("tags", []),
            )
            self._templates[template_type.value] = template

    def register(self, template: AgentTemplate) -> bool:
        """Register a template.

        Args:
            template: Template to register

        Returns:
            True if registration successful
        """
        with self._lock:
            # Validate template
            errors = template.validate()
            if errors:
                logger.warning(f"Template validation failed: {errors}")
                return False

            self._templates[template.name] = template
            logger.debug(f"Registered template: {template.name}")
            return True

    def unregister(self, name: str) -> bool:
        """Unregister a template.

        Args:
            name: Template name

        Returns:
            True if template was removed
        """
        with self._lock:
            if name in self._templates:
                del self._templates[name]
                return True
            return False

    def get(self, name: str) -> Optional[AgentTemplate]:
        """Get a template by name.

        Args:
            name: Template name

        Returns:
            Template or None if not found
        """
        with self._lock:
            return self._templates.get(name)

    def get_by_type(self, template_type: TemplateType) -> Optional[AgentTemplate]:
        """Get a template by type.

        Args:
            template_type: Template type

        Returns:
            Template or None if not found
        """
        return self.get(template_type.value)

    def list_templates(self) -> List[str]:
        """List all registered template names.

        Returns:
            List of template names
        """
        with self._lock:
            return list(self._templates.keys())

    def list_by_tags(self, tags: List[str]) -> List[AgentTemplate]:
        """Find templates by tags.

        Args:
            tags: Tags to search for

        Returns:
            Matching templates
        """
        with self._lock:
            results = []
            for template in self._templates.values():
                if any(tag in template.tags for tag in tags):
                    results.append(template)
            return results

    def customize_template(
        self,
        name: str,
        **kwargs: Any,
    ) -> Optional[AgentTemplate]:
        """Create a customized copy of a template.

        Args:
            name: Template name
            **kwargs: Customization options

        Returns:
            Customized template or None
        """
        template = self.get(name)
        if template:
            return template.customize(**kwargs)
        return None

    def instantiate(
        self,
        name: str,
        custom_config: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Instantiate a template for use.

        Args:
            name: Template name
            custom_config: Optional configuration overrides

        Returns:
            Instantiated configuration or None
        """
        template = self.get(name)
        if not template:
            return None

        # Start with base config
        config = template.config.to_dict()

        # Apply custom overrides
        if custom_config:
            config.update(custom_config)

        # Run instantiation hooks
        for hook in self._instantiation_hooks:
            try:
                hook(template)
            except Exception as e:
                logger.warning(f"Instantiation hook failed: {e}")

        # Add metadata
        config["_template_name"] = template.name
        config["_template_type"] = template.template_type.value
        config["_instantiated_at"] = time.time()

        return config

    def add_instantiation_hook(self, hook: Callable[[AgentTemplate], None]) -> None:
        """Add a hook to run on template instantiation.

        Args:
            hook: Function to call on instantiation
        """
        self._instantiation_hooks.append(hook)

    def validate_template(self, name: str) -> List[str]:
        """Validate a template.

        Args:
            name: Template name

        Returns:
            List of validation errors
        """
        template = self.get(name)
        if not template:
            return ["Template not found"]

        return template.validate()

    def export_all(self) -> Dict[str, Any]:
        """Export all templates.

        Returns:
            Dictionary of all templates
        """
        with self._lock:
            return {name: template.to_dict() for name, template in self._templates.items()}

    def import_templates(self, data: Dict[str, Any]) -> int:
        """Import templates from data.

        Args:
            data: Template data

        Returns:
            Number of templates imported
        """
        count = 0
        for name, template_data in data.items():
            template = AgentTemplate.from_dict(template_data)
            if self.register(template):
                count += 1
        return count

    def get_stats(self) -> Dict[str, Any]:
        """Get registry statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                "total_templates": len(self._templates),
                "template_types": list(
                    set(t.template_type.value for t in self._templates.values())
                ),
                "hooks_count": len(self._instantiation_hooks),
            }
