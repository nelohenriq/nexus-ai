"""Unit tests for Agent Templates."""

import pytest
import time

from nexus.orchestration.templates import (
    AgentTemplate,
    TemplateRegistry,
    TemplateType,
    TemplateConfig,
)


class TestTemplateType:
    """Tests for TemplateType enum."""

    def test_all_types_defined(self):
        """Test all template types are defined."""
        assert TemplateType.RESEARCHER.value == "researcher"
        assert TemplateType.DEVELOPER.value == "developer"
        assert TemplateType.REVIEWER.value == "reviewer"
        assert TemplateType.TESTER.value == "tester"
        assert TemplateType.ANALYST.value == "analyst"
        assert TemplateType.WRITER.value == "writer"
        assert TemplateType.SECURITY.value == "security"
        assert TemplateType.DEVOPS.value == "devops"
        assert TemplateType.MANAGER.value == "manager"
        assert TemplateType.COORDINATOR.value == "coordinator"


class TestTemplateConfig:
    """Tests for TemplateConfig."""

    def test_init(self):
        """Test TemplateConfig initialization."""
        config = TemplateConfig()

        assert config.system_prompt == ""
        assert config.max_tokens == 4096
        assert config.temperature == 0.7
        assert config.tools == []
        assert config.capabilities == []

    def test_custom_config(self):
        """Test TemplateConfig with custom values."""
        config = TemplateConfig(
            system_prompt="You are a helpful assistant",
            max_tokens=8192,
            temperature=0.5,
            tools=["web_search", "code_editor"],
            capabilities=["web_browsing", "coding"],
        )

        assert config.system_prompt == "You are a helpful assistant"
        assert config.max_tokens == 8192
        assert config.temperature == 0.5
        assert len(config.tools) == 2
        assert "coding" in config.capabilities

    def test_to_dict(self):
        """Test TemplateConfig to_dict."""
        config = TemplateConfig(
            system_prompt="test",
            max_tokens=2048,
        )

        data = config.to_dict()
        assert data["system_prompt"] == "test"
        assert data["max_tokens"] == 2048

    def test_from_dict(self):
        """Test TemplateConfig from_dict."""
        data = {
            "system_prompt": "test prompt",
            "max_tokens": 1024,
            "temperature": 0.9,
            "tools": ["tool1"],
        }

        config = TemplateConfig.from_dict(data)
        assert config.system_prompt == "test prompt"
        assert config.max_tokens == 1024
        assert config.temperature == 0.9


class TestAgentTemplate:
    """Tests for AgentTemplate."""

    def test_init(self):
        """Test AgentTemplate initialization."""
        config = TemplateConfig(system_prompt="test")
        template = AgentTemplate(
            name="test_template",
            template_type=TemplateType.DEVELOPER,
            description="Test template",
            config=config,
        )

        assert template.name == "test_template"
        assert template.template_type == TemplateType.DEVELOPER
        assert template.description == "Test template"
        assert template.version == "1.0.0"

    def test_to_dict(self):
        """Test AgentTemplate to_dict."""
        config = TemplateConfig(system_prompt="test")
        template = AgentTemplate(
            name="test",
            template_type=TemplateType.RESEARCHER,
            description="desc",
            config=config,
        )

        data = template.to_dict()
        assert data["name"] == "test"
        assert data["template_type"] == "researcher"

    def test_from_dict(self):
        """Test AgentTemplate from_dict."""
        data = {
            "name": "test",
            "template_type": "developer",
            "description": "test desc",
            "config": {"system_prompt": "prompt"},
            "version": "2.0.0",
        }

        template = AgentTemplate.from_dict(data)
        assert template.name == "test"
        assert template.template_type == TemplateType.DEVELOPER
        assert template.version == "2.0.0"

    def test_customization(self):
        """Test template customization."""
        config = TemplateConfig(
            system_prompt="original",
            temperature=0.7,
        )
        template = AgentTemplate(
            name="base",
            template_type=TemplateType.DEVELOPER,
            description="base template",
            config=config,
        )

        customized = template.customize(
            temperature=0.3,
            tools=["new_tool"],
        )

        assert customized.config.temperature == 0.3
        assert customized.config.tools == ["new_tool"]
        assert customized.config.system_prompt == "original"
        assert "customized" in customized.tags

    def test_validate(self):
        """Test template validation."""
        config = TemplateConfig(system_prompt="test", max_tokens=100)
        template = AgentTemplate(
            name="valid",
            template_type=TemplateType.DEVELOPER,
            description="valid template",
            config=config,
        )

        errors = template.validate()
        assert len(errors) == 0

    def test_validate_missing_name(self):
        """Test validation with missing name."""
        config = TemplateConfig()
        template = AgentTemplate(
            name="",
            template_type=TemplateType.DEVELOPER,
            description="test",
            config=config,
        )

        errors = template.validate()
        assert "Template name is required" in errors

    def test_validate_invalid_tokens(self):
        """Test validation with invalid max_tokens."""
        config = TemplateConfig(max_tokens=0)
        template = AgentTemplate(
            name="test",
            template_type=TemplateType.DEVELOPER,
            description="test",
            config=config,
        )

        errors = template.validate()
        assert any("max_tokens" in e for e in errors)

    def test_validate_invalid_temperature(self):
        """Test validation with invalid temperature."""
        config = TemplateConfig(temperature=3.0)
        template = AgentTemplate(
            name="test",
            template_type=TemplateType.DEVELOPER,
            description="test",
            config=config,
        )

        errors = template.validate()
        assert any("temperature" in e for e in errors)


class TestTemplateRegistry:
    """Tests for TemplateRegistry."""

    def test_init(self):
        """Test TemplateRegistry initialization."""
        registry = TemplateRegistry()

        # Should have default templates loaded
        assert len(registry.list_templates()) >= 10

    def test_get_default_template(self):
        """Test getting default template."""
        registry = TemplateRegistry()

        template = registry.get("researcher")
        assert template is not None
        assert template.template_type == TemplateType.RESEARCHER

    def test_get_by_type(self):
        """Test getting template by type."""
        registry = TemplateRegistry()

        template = registry.get_by_type(TemplateType.DEVELOPER)
        assert template is not None
        assert template.name == "developer"

    def test_register_template(self):
        """Test registering a custom template."""
        registry = TemplateRegistry()

        config = TemplateConfig(system_prompt="custom prompt")
        template = AgentTemplate(
            name="custom_agent",
            template_type=TemplateType.DEVELOPER,
            description="Custom agent",
            config=config,
        )

        result = registry.register(template)
        assert result is True
        assert registry.get("custom_agent") is not None

    def test_unregister_template(self):
        """Test unregistering a template."""
        registry = TemplateRegistry()

        result = registry.unregister("researcher")
        assert result is True
        assert registry.get("researcher") is None

    def test_list_templates(self):
        """Test listing templates."""
        registry = TemplateRegistry()

        templates = registry.list_templates()
        assert len(templates) >= 10
        assert "researcher" in templates
        assert "developer" in templates

    def test_list_by_tags(self):
        """Test finding templates by tags."""
        registry = TemplateRegistry()

        templates = registry.list_by_tags(["research"])
        assert len(templates) > 0
        assert any(t.name == "researcher" for t in templates)

    def test_customize_template(self):
        """Test customizing a template."""
        registry = TemplateRegistry()

        customized = registry.customize_template(
            "developer",
            temperature=0.1,
            max_tokens=1000,
        )

        assert customized is not None
        assert customized.config.temperature == 0.1
        assert customized.config.max_tokens == 1000

    def test_instantiate(self):
        """Test instantiating a template."""
        registry = TemplateRegistry()

        config = registry.instantiate("researcher")
        assert config is not None
        assert "_template_name" in config
        assert config["_template_name"] == "researcher"

    def test_instantiate_with_custom(self):
        """Test instantiating with custom config."""
        registry = TemplateRegistry()

        config = registry.instantiate(
            "developer",
            custom_config={"max_tokens": 500},
        )

        assert config is not None
        assert config["max_tokens"] == 500

    def test_add_instantiation_hook(self):
        """Test adding instantiation hook."""
        registry = TemplateRegistry()
        hook_called = [False]

        def hook(template):
            hook_called[0] = True

        registry.add_instantiation_hook(hook)
        registry.instantiate("researcher")

        assert hook_called[0]

    def test_validate_template(self):
        """Test validating a template in registry."""
        registry = TemplateRegistry()

        errors = registry.validate_template("researcher")
        assert len(errors) == 0

    def test_validate_nonexistent_template(self):
        """Test validating nonexistent template."""
        registry = TemplateRegistry()

        errors = registry.validate_template("nonexistent")
        assert "Template not found" in errors

    def test_export_import_templates(self):
        """Test exporting and importing templates."""
        registry = TemplateRegistry()

        exported = registry.export_all()
        assert len(exported) >= 10

        # Modify registry
        registry.unregister("researcher")

        # Import back
        count = registry.import_templates(exported)
        assert count >= 10

    def test_get_stats(self):
        """Test getting registry stats."""
        registry = TemplateRegistry()

        stats = registry.get_stats()
        assert "total_templates" in stats
        assert stats["total_templates"] >= 10
