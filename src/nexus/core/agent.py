"""Agent Loop Implementation - Core agent execution."""

import asyncio
import json
import logging
from typing import Optional, List, Dict, Any, AsyncIterator
from dataclasses import dataclass, field
from enum import Enum

from nexus.ports.llm_port import Message, MessageRole, ToolCall, ToolResult, Response
from nexus.behavior.caveman import CavemanLevel

logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent execution state."""

    IDLE = "idle"
    RUNNING = "running"
    WAITING_TOOL = "waiting_tool"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class AgentConfig:
    """Configuration for agent."""

    system_prompt: str = "You are a helpful AI assistant."
    tools: List[Dict] = field(default_factory=list)
    max_iterations: int = 10
    max_tokens: int = 4096
    temperature: float = 0.7
    continue_on_tool_error: bool = True

    # ReflectionLoop config (Karpathy autoresearch-style self-critique)
    max_reflection_loops: int = 0  # 0 = disabled
    reflection_score_threshold: float = 8.0  # Converge if score >= this
    reflection_time_budget_ms: float = 0.0  # 0 = no budget

    # CavemanFilter config (output compression)
    caveman_level: CavemanLevel = CavemanLevel.LITE  # Compression level


@dataclass
class AgentContext:
    """Agent execution context."""

    messages: List[Message] = field(default_factory=list)
    tool_results: List[ToolResult] = field(default_factory=list)
    iteration: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class AgentLoop:
    """Agent execution loop."""

    def __init__(
        self,
        llm_port,
        config: AgentConfig,
        tool_registry=None,
    ):
        self.llm_port = llm_port
        self.config = config
        self.tool_registry = tool_registry
        self._context = AgentContext()
        self._state = AgentState.IDLE

    async def run(self, user_message: str, initial_context: Dict = None) -> Response:
        """Run the agent loop."""
        if initial_context:
            self._context.metadata.update(initial_context)

        self._add_message(MessageRole.SYSTEM, self.config.system_prompt)
        self._add_message(MessageRole.USER, user_message)

        self._state = AgentState.RUNNING
        logger.info(f"Agent started with message: {user_message[:50]}...")

        response = None
        try:
            while self._context.iteration < self.config.max_iterations:
                response = await self._execute_iteration()

                # Handle case where response is None
                if response is None:
                    logger.warning("Received null response from LLM")
                    break

                if self._should_terminate(response):
                    break

                if response.tool_calls:
                    logger.info(f"Tool calls detected: {len(response.tool_calls)}")
                    for tc in response.tool_calls:
                        logger.info(f"  - {tc.name}: {tc.arguments}")
                    self._state = AgentState.WAITING_TOOL
                    tool_results = await self._execute_tools(response.tool_calls)

                    for result in tool_results:
                        self._add_tool_result(result)

                    self._state = AgentState.RUNNING
                else:
                    logger.info("No tool calls, ending loop")
                    break

            self._state = AgentState.COMPLETED
            logger.info(f"Agent completed after {self._context.iteration} iterations")

            # Ensure we always return a response
            if response is None:
                return Response(content="Error: No response generated", tool_calls=[])
            return response

        except Exception as e:
            logger.error(f"Agent error: {e}")
            self._state = AgentState.ERROR
            # Return a default response instead of raising
            return Response(content=f"Error: {str(e)}", tool_calls=[])

    async def _execute_iteration(self) -> Response:
        """Execute one iteration of the agent loop."""
        self._context.iteration += 1

        try:
            response = await self.llm_port.chat(
                messages=self._context.messages,
                tools=self.config.tools if self.config.tools else None,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )

            if response.content:
                self._add_message(MessageRole.ASSISTANT, response.content)

            if response.usage:
                self._context.total_tokens += response.usage.get("input_tokens", 0)
                self._context.total_tokens += response.usage.get("output_tokens", 0)

            return response

        except Exception as e:
            logger.error(f"Iteration error: {e}")
            raise

    def _should_terminate(self, response: Response) -> bool:
        """Determine if agent should terminate."""
        # Continue if there are tool calls to execute (even with no content)
        if response.tool_calls:
            return False
        # Terminate if there's content or if we're in COMPLETED state
        return bool(response.content) or self._state == AgentState.COMPLETED

    async def _execute_tools(self, tool_calls: List[ToolCall]) -> List[ToolResult]:
        """Execute tool calls."""
        results = []

        for tc in tool_calls:
            try:
                logger.info(f"Executing tool: {tc.name}")

                args = tc.arguments
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {"raw": args}

                result = await self.tool_registry.execute(
                    tool_name=tc.name,
                    arguments=args,
                )

                results.append(
                    ToolResult(
                        tool_call_id=tc.id,
                        content=str(result.result) if result.success else f"Error: {result.error}",
                        is_error=not result.success,
                    )
                )

            except Exception as e:
                logger.error(f"Tool execution failed: {e}")

                results.append(
                    ToolResult(
                        tool_call_id=tc.id,
                        content=f"Error: {str(e)}",
                        is_error=True,
                    )
                )

        return results

    def _add_message(self, role: MessageRole, content: str) -> None:
        """Add a message to context."""
        self._context.messages.append(Message(role=role, content=content))

    def _add_tool_result(self, result: ToolResult) -> None:
        """Add a tool result to context."""
        self._context.tool_results.append(result)

        self._context.messages.append(
            Message(
                role=MessageRole.TOOL,
                content=result.content,
                tool_call_id=result.tool_call_id,
            )
        )

    def get_state_dict(self) -> Dict[str, Any]:
        """Get serializable state for checkpointing."""
        return {
            "state": self._state.value,
            "messages": [
                {"role": m.role.value, "content": m.content} for m in self._context.messages
            ],
            "iteration": self._context.iteration,
            "total_tokens": self._context.total_tokens,
            "total_cost": self._context.total_cost,
            "metadata": self._context.metadata,
        }

    async def load_state_dict(self, state: Dict[str, Any]) -> None:
        """Load state from checkpoint."""
        self._state = AgentState(state.get("state", "idle"))
        self._context.iteration = state.get("iteration", 0)
        self._context.total_tokens = state.get("total_tokens", 0)
        self._context.total_cost = state.get("total_cost", 0.0)
        self._context.metadata = state.get("metadata", {})

        self._context.messages = [
            Message(role=MessageRole(m["role"]), content=m["content"])
            for m in state.get("messages", [])
        ]


class Agent:
    """Agent with LLM and tools."""

    def __init__(
        self,
        llm_port,
        name: str = "default",
        config: Optional[AgentConfig] = None,
        tool_registry=None,
    ):
        self.llm_port = llm_port
        self.name = name
        self.config = config or AgentConfig()
        self.tool_registry = tool_registry
        self.loop = AgentLoop(llm_port, self.config, tool_registry)

    async def chat(self, message: str) -> str:
        """Send a message and get response."""
        response = await self.loop.run(message)
        return response.content

    def get_status(self) -> Dict[str, Any]:
        """Get agent status."""
        return {
            "name": self.name,
            "state": self.loop._state.value,
            "iteration": self.loop._context.iteration,
            "messages": len(self.loop._context.messages),
            "total_tokens": self.loop._context.total_tokens,
        }
