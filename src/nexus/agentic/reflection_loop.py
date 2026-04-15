"""ReflectionLoop - Karpathy autoresearch-style iterative self-critique.

Extends existing SelfCritique into a configurable loop:
- Agent generates output
- SelfCritique evaluates quality
- If score < threshold, regenerate with critique context
- Loop up to max_loops times

Inspired by Karpathy's autoresearch pattern (~72K stars).
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class ReflectionState(Enum):
    """Reflection loop state."""

    PENDING = "pending"
    GENERATING = "generating"
    EVALUATING = "evaluating"
    CONVERGED = "converged"
    MAX_LOOPS_REACHED = "max_loops_reached"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(slots=True)
class ReflectionIteration:
    """Single reflection iteration result."""

    iteration: int
    state: ReflectionState
    generated_text: str
    score: float
    issues: List[str]
    improvements: List[str]
    latency_ms: float
    tokens_used: int = 0


@dataclass(slots=True)
class ReflectionResult:
    """Final result from reflection loop."""

    final_text: str
    best_text: str
    best_score: float
    iterations: int
    total_tokens: int
    total_latency_ms: float
    final_state: ReflectionState
    all_iterations: List[ReflectionIteration] = field(default_factory=list)

    @property
    def converged(self) -> bool:
        """True if loop converged before hitting max_loops."""
        return self.final_state == ReflectionState.CONVERGED

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for serialization."""
        return {
            "final_text": self.final_text,
            "best_text": self.best_text,
            "best_score": self.best_score,
            "iterations": self.iterations,
            "total_tokens": self.total_tokens,
            "total_latency_ms": self.total_latency_ms,
            "converged": self.converged,
            "final_state": self.final_state.value,
            "iteration_details": [
                {
                    "iteration": i.iteration,
                    "state": i.state.value,
                    "score": i.score,
                    "issues": i.issues,
                    "latency_ms": i.latency_ms,
                    "tokens_used": i.tokens_used,
                }
                for i in self.all_iterations
            ],
        }


@dataclass(slots=True)
class ReflectionConfig:
    """Configuration for reflection loop."""

    max_loops: int = 0  # 0 = disabled
    score_threshold: float = 8.0  # Converge if score >= this
    time_budget_ms: float = 0.0  # 0 = no budget
    include_iteration_metadata: bool = False  # If True, add reflection context to prompt
    min_score: float = 0.0  # Minimum score to accept (below = use best so far)


# Prompt template for self-evaluation
EVAL_PROMPT_TEMPLATE = """Evaluate this text for quality and return ONLY valid JSON.

Text to evaluate:
---
{text}
---

Criteria:
- Score 0-10 (10 = perfect)
- List specific issues (be harsh)
- List specific improvements (be actionable)
- Verdict: "pass" if score >= 7, else "fail"

Return ONLY this JSON format (no markdown, no explanation):
{{"score": 8.5, "issues": ["issue1", "issue2"], "improvements": ["fix1", "fix2"], "verdict": "pass"}}
"""


# Prompt template for regeneration with critique
REGEN_PROMPT_TEMPLATE = """You generated this text:
---
{original_text}
---

Self-critique evaluation:
- Score: {score}/10
- Issues found: {issues}
- Suggested improvements: {improvements}

Please regenerate the text, addressing the issues while keeping the improvements.
Write ONLY the regenerated text (no explanation).
"""


class ReflectionLoop:
    """Karpathy-style iterative self-critique loop.

    Pattern:
    1. Generate initial output
    2. Self-critique evaluates quality (score, issues, improvements)
    3. If score < threshold, regenerate with critique context
    4. Loop until converged or max_loops reached

    Extends the existing SelfCritique class from engine.py into a loop.

    Usage:
        loop = ReflectionLoop(
            generate_fn=lambda prompt: llm.chat([Message(role="user", content=prompt)]),
            evaluate_fn=lambda text: self_critique.evaluate(text),
            config=ReflectionConfig(max_loops=3, score_threshold=8.0)
        )
        result = await loop.run(initial_prompt)
    """

    def __init__(
        self,
        generate_fn: Callable[[str], Any],
        evaluate_fn: Callable[[str, str, str], Dict[str, Any]],
        config: Optional[ReflectionConfig] = None,
    ):
        """Initialize ReflectionLoop.

        Args:
            generate_fn: Async function that takes prompt, returns text.
                        Signature: async def generate(prompt: str) -> str
            evaluate_fn: Async function for self-critique evaluation.
                        Signature: async def evaluate(text, context, goal) -> Dict
            config: Reflection configuration. Defaults to disabled (max_loops=0).
        """
        self.generate_fn = generate_fn
        self.evaluate_fn = evaluate_fn
        self.config = config or ReflectionConfig()

        # Cache best result across iterations
        self._best_text: str = ""
        self._best_score: float = 0.0
        self._iterations: List[ReflectionIteration] = []

    async def run(self, initial_text: str, goal: str = "") -> ReflectionResult:
        """Run reflection loop on initial text.

        Args:
            initial_text: The text to reflect on and improve.
            goal: Optional goal/context for evaluation.

        Returns:
            ReflectionResult with best text and iteration metadata.
        """
        # If disabled, return initial text immediately
        if self.config.max_loops <= 0:
            return ReflectionResult(
                final_text=initial_text,
                best_text=initial_text,
                best_score=0.0,
                iterations=0,
                total_tokens=0,
                total_latency_ms=0.0,
                final_state=ReflectionState.PENDING,
            )

        self._best_text = initial_text
        self._best_score = 0.0
        self._iterations = []
        start_time = time.monotonic()

        logger.info(
            f"Starting ReflectionLoop: max_loops={self.config.max_loops}, "
            f"score_threshold={self.config.score_threshold}"
        )

        current_text = initial_text

        for i in range(1, self.config.max_loops + 1):
            # Check time budget
            if self.config.time_budget_ms > 0:
                elapsed_ms = (time.monotonic() - start_time) * 1000
                if elapsed_ms >= self.config.time_budget_ms:
                    logger.info(f"ReflectionLoop: time budget exceeded at iteration {i}")
                    break

            logger.debug(f"ReflectionLoop iteration {i}/{self.config.max_loops}")

            try:
                # Generate iteration
                iter_result = await self._run_iteration(i, current_text, goal)

                self._iterations.append(iter_result)

                # Update best if this is better
                if iter_result.score > self._best_score:
                    self._best_score = iter_result.score
                    self._best_text = iter_result.generated_text
                    logger.info(f"New best score: {iter_result.score} at iteration {i}")

                # Check convergence
                if iter_result.score >= self.config.score_threshold:
                    logger.info(
                        f"ReflectionLoop converged at iteration {i} "
                        f"(score={iter_result.score} >= {self.config.score_threshold})"
                    )
                    return self._build_result(
                        current_text=current_text,
                        iterations=self._iterations,
                        final_state=ReflectionState.CONVERGED,
                        start_time=start_time,
                    )

                # If iteration failed or score too low, prepare regeneration prompt
                if (
                    iter_result.state == ReflectionState.ERROR
                    or iter_result.score < self.config.min_score
                ):
                    logger.warning(
                        f"ReflectionLoop iteration {i} had issues "
                        f"(score={iter_result.score}, state={iter_result.state})"
                    )
                    # Use best text so far for next iteration
                    current_text = self._best_text
                else:
                    # Prepare regeneration prompt for next iteration
                    current_text = self._prepare_regen_prompt(
                        original_text=current_text,
                        score=iter_result.score,
                        issues=iter_result.issues,
                        improvements=iter_result.improvements,
                    )

            except Exception as e:
                logger.error(f"ReflectionLoop iteration {i} failed: {e}")
                self._iterations.append(
                    ReflectionIteration(
                        iteration=i,
                        state=ReflectionState.ERROR,
                        generated_text=current_text,
                        score=0.0,
                        issues=[str(e)],
                        improvements=[],
                        latency_ms=0.0,
                    )
                )
                break

        # Max loops reached
        logger.info(f"ReflectionLoop: max_loops ({self.config.max_loops}) reached")
        return self._build_result(
            current_text=current_text,
            iterations=self._iterations,
            final_state=ReflectionState.MAX_LOOPS_REACHED,
            start_time=start_time,
        )

    async def _run_iteration(self, iteration: int, text: str, goal: str) -> ReflectionIteration:
        """Run a single reflection iteration: generate → evaluate."""
        iter_start = time.monotonic()
        state = ReflectionState.GENERATING

        try:
            # Step 1: Generate (if not first iteration with initial text)
            generated = text

            # Step 2: Evaluate
            state = ReflectionState.EVALUATING
            evaluation = await self.evaluate_fn(
                action=text[:200] if len(text) > 200 else text,
                result=generated,
                context=goal,
            )

            score = evaluation.get("score", 5.0)
            issues = evaluation.get("issues", [])
            improvements = evaluation.get("improvements", [])

            latency_ms = (time.monotonic() - iter_start) * 1000

            return ReflectionIteration(
                iteration=iteration,
                state=ReflectionState.EVALUATING,
                generated_text=generated,
                score=score,
                issues=issues,
                improvements=improvements,
                latency_ms=latency_ms,
                tokens_used=0,  # Would need to track from LLM response
            )

        except Exception as e:
            logger.error(f"Iteration {iteration} failed: {e}")
            return ReflectionIteration(
                iteration=iteration,
                state=ReflectionState.ERROR,
                generated_text=text,
                score=0.0,
                issues=[str(e)],
                improvements=[],
                latency_ms=(time.monotonic() - iter_start) * 1000,
            )

    def _prepare_regen_prompt(
        self, original_text: str, score: float, issues: List[str], improvements: List[str]
    ) -> str:
        """Prepare prompt for regeneration based on critique."""
        issues_str = "; ".join(issues) if issues else "no specific issues"
        improvements_str = (
            "; ".join(improvements) if improvements else "improve clarity and accuracy"
        )

        prompt = REGEN_PROMPT_TEMPLATE.format(
            original_text=original_text,
            score=score,
            issues=issues_str,
            improvements=improvements_str,
        )

        # Optionally include iteration metadata in prompt
        if self.config.include_iteration_metadata:
            prompt += f"\n\n[Reflection metadata: score={score}/10, iterations_used={len(self._iterations)}]"

        return prompt

    def _build_result(
        self,
        current_text: str,
        iterations: List[ReflectionIteration],
        final_state: ReflectionState,
        start_time: float,
    ) -> ReflectionResult:
        """Build final ReflectionResult from iterations."""
        total_latency_ms = (time.monotonic() - start_time) * 1000
        total_tokens = sum(i.tokens_used for i in iterations)

        return ReflectionResult(
            final_text=current_text,
            best_text=self._best_text,
            best_score=self._best_score,
            iterations=len(iterations),
            total_tokens=total_tokens,
            total_latency_ms=total_latency_ms,
            final_state=final_state,
            all_iterations=iterations,
        )


async def run_reflection_simple(
    generate_fn: Callable[[str], Any],
    initial_text: str,
    max_loops: int = 3,
    score_threshold: float = 8.0,
) -> str:
    """Simple helper for one-off reflection.

    Args:
        generate_fn: Async function for text generation.
        initial_text: Text to reflect on.
        max_loops: Max reflection iterations.
        score_threshold: Score threshold for convergence.

    Returns:
        Best text after reflection.
    """
    config = ReflectionConfig(
        max_loops=max_loops,
        score_threshold=score_threshold,
    )

    # Default evaluation using generate_fn for self-critique
    async def simple_evaluate(action: str, result: str, context: str) -> Dict[str, Any]:
        """Simple self-evaluation using the same generate_fn."""
        prompt = EVAL_PROMPT_TEMPLATE.format(text=result)
        try:
            response = await generate_fn(prompt)
            # Try to parse JSON response
            import json

            # Handle Response objects
            text = response.content if hasattr(response, "content") else str(response)

            # Extract JSON from response
            json_match = None
            for line in text.split("\n"):
                line = line.strip()
                if line.startswith("{") and not json_match:
                    json_match = line
                elif line.endswith("}") and json_match:
                    json_match += "\n" + line
                    break

            if json_match:
                eval_result = json.loads(json_match)
                return {
                    "score": eval_result.get("score", 5.0),
                    "issues": eval_result.get("issues", []),
                    "improvements": eval_result.get("improvements", []),
                    "verdict": eval_result.get("verdict", "fail"),
                }
        except Exception as e:
            logger.warning(f"Simple evaluate failed: {e}")

        return {"score": 5.0, "issues": [], "improvements": [], "verdict": "fail"}

    loop = ReflectionLoop(
        generate_fn=generate_fn,
        evaluate_fn=simple_evaluate,
        config=config,
    )

    result = await loop.run(initial_text)
    return result.best_text
