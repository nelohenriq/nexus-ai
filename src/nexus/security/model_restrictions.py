"""Model Restrictions - Control which models can be used."""

from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field
from enum import Enum


class ModelCapability(Enum):
    """Model capabilities."""

    VISION = "vision"
    TOOLS = "tools"
    STREAMING = "streaming"
    EXTENDED_CONTEXT = "extended_context"
    JSON_MODE = "json_mode"


@dataclass
class ModelInfo:
    """Information about a model."""

    provider: str
    model_id: str
    capabilities: Set[ModelCapability]
    max_tokens: int
    cost_per_1k_input: float
    cost_per_1k_output: float
    allowed_roles: Set[str] = field(default_factory=set)


@dataclass
class ModelRestrictionsConfig:
    """Configuration for model restrictions."""

    default_allowed: bool = True
    allowed_providers: Optional[Set[str]] = None
    denied_providers: Set[str] = field(default_factory=set)
    allowed_models: Optional[Set[str]] = None
    denied_models: Set[str] = field(default_factory=set)
    max_cost_per_request: Optional[float] = None
    require_capabilities: Set[ModelCapability] = field(default_factory=set)


class ModelRestrictions:
    """Restrict which models can be used."""

    def __init__(self, config: Optional[ModelRestrictionsConfig] = None):
        self.config = config or ModelRestrictionsConfig()
        self._models: Dict[str, ModelInfo] = {}
        self._role_model_whitelist: Dict[str, Set[str]] = {}

    def register_model(self, model_key: str, info: ModelInfo) -> None:
        """Register a model with its capabilities."""
        self._models[model_key] = info

    def check_model(
        self,
        provider: str,
        model: str,
        role: Optional[str] = None,
        required_capabilities: Optional[Set[ModelCapability]] = None,
    ) -> tuple[bool, Optional[str]]:
        """Check if model use is allowed.

        Returns:
            Tuple of (allowed, reason_if_denied)
        """
        model_key = f"{provider}/{model}"

        if self.config.denied_providers and provider in self.config.denied_providers:
            return False, f"Provider '{provider}' is denied"

        if self.config.denied_models and model_key in self.config.denied_models:
            return False, f"Model '{model_key}' is denied"

        if self.config.allowed_providers is not None:
            if provider not in self.config.allowed_providers:
                return False, f"Provider '{provider}' is not allowed"

        if self.config.allowed_models is not None:
            if model_key not in self.config.allowed_models:
                return False, f"Model '{model_key}' is not allowed"

        if role:
            if role in self._role_model_whitelist:
                allowed = self._role_model_whitelist[role]
                if model_key not in allowed:
                    return False, f"Model '{model_key}' not allowed for role '{role}'"

            if model_key in self._models:
                model_info = self._models[model_key]
                if model_info.allowed_roles and role not in model_info.allowed_roles:
                    return False, f"Model '{model_key}' not allowed for role '{role}'"

        caps_needed = required_capabilities or self.config.require_capabilities
        if caps_needed and model_key in self._models:
            model_info = self._models[model_key]
            missing = caps_needed - model_info.capabilities
            if missing:
                return False, f"Model lacks capabilities: {missing}"

        return True, None

    def set_role_models(self, role: str, models: Set[str]) -> None:
        """Set models allowed for a role."""
        self._role_model_whitelist[role] = models

    def get_allowed_models(self, role: Optional[str] = None) -> List[str]:
        """Get list of allowed models."""
        if role and role in self._role_model_whitelist:
            return list(self._role_model_whitelist[role])

        all_models = list(self._models.keys())

        if self.config.allowed_models:
            return [m for m in all_models if m in self.config.allowed_models]

        if self.config.denied_models:
            return [m for m in all_models if m not in self.config.denied_models]

        return all_models

    def get_model_info(self, provider: str, model: str) -> Optional[ModelInfo]:
        """Get information about a model."""
        return self._models.get(f"{provider}/{model}")

    def estimate_cost(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int = 0,
    ) -> Optional[float]:
        """Estimate cost for a request."""
        model_key = f"{provider}/{model}"
        info = self._models.get(model_key)

        if not info:
            return None

        input_cost = (input_tokens / 1000) * info.cost_per_1k_input
        output_cost = (output_tokens / 1000) * info.cost_per_1k_output

        return input_cost + output_cost
