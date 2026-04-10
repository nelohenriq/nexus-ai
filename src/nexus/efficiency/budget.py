"""Budget Enforcement - Hard stop on token/cost limits."""

from typing import Optional, Callable, Dict
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when budget is exceeded."""

    pass


@dataclass
class BudgetConfig:
    """Configuration for budget enforcement."""

    max_tokens: Optional[int] = None
    max_cost_usd: Optional[float] = None
    alert_callback: Optional[Callable[[float, str], None]] = None
    alert_thresholds: list[float] = field(default_factory=lambda: [0.5, 0.75, 0.9])


class BudgetEnforcer:
    """Hard stop on token/cost limits."""

    PRICING: Dict[tuple, Dict[str, float]] = {
        ("openai", "gpt-4o"): {"input": 0.0025, "output": 0.01},
        ("openai", "gpt-4o-mini"): {"input": 0.00015, "output": 0.0006},
        ("openai", "gpt-4-turbo"): {"input": 0.01, "output": 0.03},
        ("openai", "gpt-4"): {"input": 0.03, "output": 0.06},
        ("openai", "gpt-3.5-turbo"): {"input": 0.0005, "output": 0.0015},
        ("anthropic", "claude-3-5-sonnet"): {"input": 0.003, "output": 0.015},
        ("anthropic", "claude-3-opus"): {"input": 0.015, "output": 0.075},
        ("anthropic", "claude-3-haiku"): {"input": 0.00025, "output": 0.00125},
        ("ollama", "*"): {"input": 0, "output": 0},
    }

    def __init__(self, config: Optional[BudgetConfig] = None):
        self.config = config or BudgetConfig()
        self._tokens_used: int = 0
        self._cost_usd: float = 0.0
        self._alerts_sent: set[float] = set()

    def estimate_cost(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        estimated_output_tokens: int = 500,
    ) -> float:
        """Estimate cost for a request."""
        key = (provider, model)
        if key not in self.PRICING:
            key = (provider, "*")

        pricing = self.PRICING.get(key, {"input": 0.01, "output": 0.03})

        return (input_tokens / 1000) * pricing["input"] + (
            estimated_output_tokens / 1000
        ) * pricing["output"]

    def check_budget(self, provider: str, model: str, input_tokens: int) -> bool:
        """Check if request is within budget."""
        if self.config.max_tokens is None and self.config.max_cost_usd is None:
            return True

        estimated_cost = self.estimate_cost(provider, model, input_tokens)

        if self.config.max_cost_usd is not None:
            projected_cost = self._cost_usd + estimated_cost
            percentage = projected_cost / self.config.max_cost_usd

            for threshold in self.config.alert_thresholds:
                if percentage >= threshold and threshold not in self._alerts_sent:
                    self._alerts_sent.add(threshold)
                    if self.config.alert_callback:
                        self.config.alert_callback(percentage, f"Budget at {threshold * 100:.0f}%")
                    logger.warning(f"Budget alert: {threshold * 100:.0f}% used")

            if projected_cost > self.config.max_cost_usd:
                raise BudgetExceededError(
                    f"Budget exceeded: ${projected_cost:.2f} > ${self.config.max_cost_usd:.2f}"
                )

        if self.config.max_tokens is not None:
            projected_tokens = self._tokens_used + input_tokens
            if projected_tokens > self.config.max_tokens:
                raise BudgetExceededError(
                    f"Token budget exceeded: {projected_tokens} > {self.config.max_tokens}"
                )

        return True

    def record_usage(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        """Record token usage."""
        self._tokens_used += input_tokens + output_tokens

        cost = self.estimate_cost(provider, model, input_tokens, output_tokens)
        self._cost_usd += cost

    def get_stats(self) -> Dict[str, any]:
        """Get budget statistics."""
        return {
            "tokens_used": self._tokens_used,
            "cost_usd": self._cost_usd,
            "max_tokens": self.config.max_tokens,
            "max_cost": self.config.max_cost_usd,
        }
