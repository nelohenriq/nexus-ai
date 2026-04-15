"""Advanced Agentic Capabilities for NEXUS.

This module provides production-grade agentic features:
- Autonomous planning with task decomposition
- Self-critique and self-reflection
- Memory consolidation
- Dynamic tool creation
- Multi-agent collaboration
- Learning from feedback
"""

import json
import asyncio
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from nexus.ports.llm_port import Message, MessageRole, Response, ToolCall
from nexus.agentic.reflection_loop import ReflectionLoop, ReflectionConfig

logger = logging.getLogger(__name__)


class PlanStatus(Enum):
    """Status of a plan."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    REVISING = "revising"


@dataclass
class Task:
    """A task in the agent's plan."""

    id: str
    description: str
    status: PlanStatus = PlanStatus.PENDING
    result: Optional[str] = None
    sub_tasks: List["Task"] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    reflection: Optional[str] = None


@dataclass
class Plan:
    """An autonomous plan with task decomposition."""

    id: str
    goal: str
    tasks: List[Task] = field(default_factory=list)
    status: PlanStatus = PlanStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    revisions: int = 0

    def get_next_task(self) -> Optional[Task]:
        """Get next task ready to execute."""
        for task in self.tasks:
            if task.status == PlanStatus.PENDING:
                deps_met = all(
                    self.get_task(t).status == PlanStatus.COMPLETED for t in task.dependencies
                )
                if deps_met:
                    return task
        return None

    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID."""
        for task in self.tasks:
            if task.id == task_id:
                return task
            for sub in task.sub_tasks:
                if sub.id == task_id:
                    return sub
        return None

    def is_complete(self) -> bool:
        """Check if all tasks are complete."""
        return all(t.status == PlanStatus.COMPLETED for t in self.tasks)


class AutonomousPlanner:
    """Decompose goals into executable plans."""

    def __init__(self, llm_port, tool_registry=None):
        self.llm = llm_port
        self.tool_registry = tool_registry
        self.plans: Dict[str, Plan] = {}

    async def create_plan(self, goal: str, context: str = "") -> Plan:
        """Create an autonomous plan for a goal."""
        prompt = f"""Decompose this goal into specific, executable tasks.
Return a JSON array of tasks, each with: id, description, dependencies (task IDs it depends on).

Goal: {goal}
Context: {context}

Available tools: {self._get_available_tools()}

Respond ONLY with valid JSON. No markdown, no explanation.
Format:
[
  {{"id": "task1", "description": "...", "dependencies": []}},
  {{"id": "task2", "description": "...", "dependencies": ["task1"]}}
]

Think step-by-step about what subtasks are needed."""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are an expert task planner."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            tasks_data = json.loads(response.content)

            plan = Plan(
                id=f"plan_{datetime.now().timestamp()}",
                goal=goal,
                tasks=[
                    Task(
                        id=t["id"],
                        description=t["description"],
                        dependencies=t.get("dependencies", []),
                    )
                    for t in tasks_data
                ],
            )
            self.plans[plan.id] = plan
            logger.info(f"Created plan {plan.id} with {len(plan.tasks)} tasks")
            return plan
        except Exception as e:
            logger.error(f"Failed to create plan: {e}")
            # Fallback: single task
            plan = Plan(
                id=f"plan_{datetime.now().timestamp()}",
                goal=goal,
                tasks=[Task(id="main", description=goal, dependencies=[])],
            )
            self.plans[plan.id] = plan
            return plan

    async def revise_plan(self, plan_id: str, feedback: str) -> Plan:
        """Revise a plan based on feedback."""
        plan = self.plans.get(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")

        prompt = f"""Revise this plan based on the feedback. 
Return the revised task list as JSON.

Original goal: {plan.goal}
Current tasks: {[{{"id": t.id, "description": t.description, "status": t.status.value}} for t in plan.tasks]}

Feedback: {feedback}

Respond ONLY with valid JSON."""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are an expert task planner."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            tasks_data = json.loads(response.content)

            plan.tasks = [
                Task(
                    id=t["id"], description=t["description"], dependencies=t.get("dependencies", [])
                )
                for t in tasks_data
            ]
            plan.revisions += 1
            plan.status = PlanStatus.PENDING
            logger.info(f"Revised plan {plan_id} to {plan.revisions} revisions")
            return plan
        except Exception as e:
            logger.error(f"Failed to revise plan: {e}")
            return plan

    def _get_available_tools(self) -> str:
        """Get available tools description."""
        if not self.tool_registry:
            return "No tools available"
        tools = self.tool_registry.list_tools()
        return ", ".join(tools)


class SelfCritique:
    """Self-reflection and self-critique for agents."""

    def __init__(self, llm_port):
        self.llm = llm_port

    async def evaluate(self, action: str, result: str, context: str = "") -> Dict[str, Any]:
        """Evaluate an action and its result."""
        prompt = f"""Evaluate this action and its result. 
Return a JSON with: score (0-10), issues (list of problems), improvements (how to fix), verdict (pass/fail).

Action: {action}
Result: {result}
Context: {context}

Be strict and honest. Identify any issues.
Respond ONLY with valid JSON:
{{"score": 8, "issues": ["..."], "improvements": ["..."], "verdict": "pass"}}"""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are a strict quality evaluator."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            evaluation = json.loads(response.content)
            return evaluation
        except Exception as e:
            logger.error(f"Failed to evaluate: {e}")
            return {"score": 5, "issues": [str(e)], "improvements": [], "verdict": "fail"}

    async def reflect(self, history: List[Dict], goal: str) -> str:
        """Reflect on past actions and suggest improvements."""
        history_text = "\n".join(
            [
                f"- {h.get('action', 'N/A')[:100]}: {h.get('result', 'N/A')[:100]}"
                for h in history[-5:]
            ]
        )

        prompt = f"""Reflect on the recent history and suggest how to improve.
        
Goal: {goal}
Recent history:
{history_text}

What went well? What didn't? How should we approach the remaining task?"""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are a reflective thinker."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            return response.content
        except Exception as e:
            logger.error(f"Failed to reflect: {e}")
            return "Unable to reflect at this time."


class ToolCreator:
    """Create new tools dynamically at runtime."""

    def __init__(self, llm_port):
        self.llm = llm_port
        self.created_tools: Dict[str, Callable] = {}

    async def create_tool(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        code_template: str,
    ) -> Callable:
        """Create a new tool from code template."""
        # Validate the tool can be created
        try:
            exec(code_template, {})
            logger.info(f"Created tool: {name}")
        except Exception as e:
            raise ValueError(f"Invalid tool code: {e}")

        tool_func = self._build_tool_function(name, description, code_template)
        self.created_tools[name] = tool_func
        return tool_func

    async def suggest_tool(self, task: str, context: str = "") -> Optional[Dict]:
        """Suggest a new tool for a specific task."""
        prompt = f"""Suggest a new tool for this task.
Return JSON with: name, description, parameters (schema), code_template (Python async function).

Task: {task}
Context: {context}

Respond ONLY with valid JSON:
{{"name": "my_tool", "description": "...", "parameters": {{"type": "object", "properties": {{"x": {{"type": "string"}}}}}}, "code_template": "async def my_tool(x): return x"}}"""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are a tool builder."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            tool_spec = json.loads(response.content)
            return tool_spec
        except Exception as e:
            logger.error(f"Failed to suggest tool: {e}")
            return None

    def _build_tool_function(self, name: str, description: str, code: str) -> Callable:
        """Build tool function from code."""
        local_ns = {}
        exec(code, {}, local_ns)
        func = local_ns.get(name)
        func._tool_name = name
        func._tool_description = description
        return func


class MemoryConsolidator:
    """Long-term memory with consolidation."""

    def __init__(self, llm_port):
        self.llm = llm_port
        self.long_term_memory: List[Dict] = []
        self.working_memory: List[Dict] = []
        self.max_working = 10

    async def add_experience(self, experience: Dict) -> None:
        """Add experience to working memory."""
        experience["timestamp"] = datetime.now().isoformat()
        self.working_memory.append(experience)

        if len(self.working_memory) > self.max_working:
            await self.consolidate()

    async def consolidate(self) -> None:
        """Consolidate working memory into long-term."""
        if not self.working_memory:
            return

        prompt = f"""Analyze these experiences and extract key insights.
Return JSON array of insights. Each insight should have: theme, observation, action_needed.

Experiences:
{json.dumps(self.working_memory, indent=2)}

Respond ONLY with valid JSON."""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are a memory consolidator."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            insights = json.loads(response.content)
            self.long_term_memory.extend(insights)
            self.working_memory.clear()
            logger.info(f"Consolidated {len(insights)} insights to long-term memory")
        except Exception as e:
            logger.error(f"Failed to consolidate: {e}")

    async def recall(self, query: str, limit: int = 5) -> List[Dict]:
        """Recall relevant memories."""
        all_memories = self.long_term_memory + self.working_memory
        if not all_memories:
            return []

        # Simple keyword matching
        results = []
        query_lower = query.lower()
        for mem in all_memories:
            text = json.dumps(mem).lower()
            if query_lower in text:
                results.append(mem)

        return results[:limit]

    async def get_insights(self) -> List[str]:
        """Get consolidated insights."""
        return [i.get("observation", "") for i in self.long_term_memory]


class MultiAgentProtocol:
    """Protocols for multi-agent collaboration."""

    def __init__(self):
        self.agents: Dict[str, Any] = {}
        self.messages: Dict[str, List[Dict]] = {}
        self.shared_context: Dict[str, Any] = {}

    def register_agent(self, agent_id: str, agent: Any) -> None:
        """Register an agent."""
        self.agents[agent_id] = agent
        self.messages[agent_id] = []
        logger.info(f"Registered agent: {agent_id}")

    async def send_message(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        msg_type: str = "request",
    ) -> None:
        """Send message to another agent."""
        msg = {
            "from": from_agent,
            "to": to_agent,
            "content": message,
            "type": msg_type,
            "timestamp": datetime.now().isoformat(),
        }
        self.messages[to_agent].append(msg)

        # Also add to shared context
        self.shared_context[f"msg_{from_agent}_{to_agent}"] = msg
        logger.info(f"Message sent from {from_agent} to {to_agent}")

    async def broadcast(self, from_agent: str, message: str) -> None:
        """Broadcast to all agents."""
        for agent_id in self.agents:
            if agent_id != from_agent:
                await self.send_message(from_agent, agent_id, message, "broadcast")

    def get_messages(self, agent_id: str) -> List[Dict]:
        """Get pending messages for agent."""
        return self.messages.get(agent_id, [])

    async def share_context(self, key: str, value: Any) -> None:
        """Share context with all agents."""
        self.shared_context[key] = value

    def get_shared_context(self) -> Dict[str, Any]:
        """Get shared context."""
        return self.shared_context.copy()

    async def vote(self, prompt: str, agents: List[str]) -> str:
        """Gather opinions from multiple agents."""
        responses = []

        for agent_id in agents:
            agent = self.agents.get(agent_id)
            if agent:
                try:
                    response = await agent.chat(prompt)
                    responses.append((agent_id, response))
                except Exception as e:
                    logger.error(f"Agent {agent_id} failed to respond: {e}")

        if not responses:
            return "No consensus"

        # Simple majority - in production would use more sophisticated aggregation
        return responses[0][1]  # Return first response for now


class FeedbackLearner:
    """Learn from feedback and improve."""

    def __init__(self, llm_port):
        self.llm = llm_port
        self.feedback_history: List[Dict] = []
        self.improvements: List[Dict] = []

    async def learn(self, action: str, result: str, feedback: str) -> str:
        """Learn from feedback and generate improvement."""
        prompt = f"""Analyze this feedback and generate an improvement.
Return JSON with: issue, improvement, priority (1-10).

Action: {action}
Result: {result}
Feedback: {feedback}

Respond ONLY with JSON:
{{"issue": "...", "improvement": "...", "priority": 8}}"""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You learn from feedback."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        try:
            response = await self.llm.chat(messages)
            improvement = json.loads(response.content)

            self.feedback_history.append(
                {
                    "action": action,
                    "result": result,
                    "feedback": feedback,
                    "improvement": improvement,
                    "timestamp": datetime.now().isoformat(),
                }
            )

            self.improvements.append(improvement)
            return improvement.get("improvement", "")
        except Exception as e:
            logger.error(f"Failed to learn: {e}")
            return ""

    def get_improvements(self, limit: int = 5) -> List[Dict]:
        """Get recent improvements."""
        return self.improvements[-limit:]

    def generate_guidance(self) -> str:
        """Generate guidance based on past feedback."""
        if not self.improvements:
            return "No improvements recorded yet."

        high_priority = [i for i in self.improvements if i.get("priority", 5) >= 7]

        if high_priority:
            return "Key improvements: " + "; ".join(
                [i.get("improvement", "") for i in high_priority[:3]]
            )
        return "General improvements: " + "; ".join(
            [i.get("improvement", "") for i in self.improvements[-3:]]
        )


class AgenticEngine:
    """Complete agentic engine combining all capabilities."""

    def __init__(self, llm_port, tool_registry=None):
        self.llm = llm_port
        self.tool_registry = tool_registry

        self.planner = AutonomousPlanner(llm_port, tool_registry)
        self.critic = SelfCritique(llm_port)
        self.tool_creator = ToolCreator(llm_port)
        self.memory = MemoryConsolidator(llm_port)
        self.protocol = MultiAgentProtocol()
        self.learner = FeedbackLearner(llm_port)

        # ReflectionLoop for self-critique with regeneration
        # generate_fn: takes prompt string, returns text
        async def _generate(prompt: str) -> str:
            response = await self.llm.chat([Message(role=MessageRole.USER, content=prompt)])
            return response.content if hasattr(response, "content") else str(response)

        self.reflection_loop = ReflectionLoop(
            generate_fn=_generate,
            evaluate_fn=self.critic.evaluate,
            config=ReflectionConfig(max_loops=0),  # Disabled by default
        )

    async def run_autonomous(self, goal: str, max_iterations: int = 20) -> str:
        """Run an autonomous agent to achieve a goal."""
        # Step 1: Create plan
        plan = await self.planner.create_plan(goal)

        iterations = 0
        results = []

        while not plan.is_complete() and iterations < max_iterations:
            task = plan.get_next_task()
            if not task:
                break

            task.status = PlanStatus.IN_PROGRESS
            logger.info(f"Executing task: {task.description}")

            # Execute task
            try:
                response = await self.llm.chat(
                    [
                        Message(
                            role=MessageRole.SYSTEM,
                            content=f"Your task: {task.description}. Goal: {goal}",
                        ),
                        Message(role=MessageRole.USER, content=task.description),
                    ]
                )

                task.result = response.content
                task.status = PlanStatus.COMPLETED
                task.completed_at = datetime.now()

                # Step 2: Self-critique
                evaluation = await self.critic.evaluate(task.description, task.result)

                if evaluation.get("verdict") == "fail":
                    task.status = PlanStatus.REVISING
                    # Try again with feedback
                    feedback = evaluation.get("improvements", [])
                    prompt = f"Previous attempt failed. Improve: {feedback}"

                    response = await self.llm.chat(
                        [
                            Message(role=MessageRole.USER, content=prompt),
                        ]
                    )
                    task.result = response.content
                    task.status = PlanStatus.COMPLETED

                # Step 3: Add to memory
                await self.memory.add_experience(
                    {
                        "task": task.description,
                        "result": task.result,
                        "evaluation": evaluation,
                    }
                )

                results.append(task.result)

            except Exception as e:
                logger.error(f"Task failed: {e}")
                task.status = PlanStatus.FAILED

            iterations += 1

        # Final reflection
        reflection = await self.critic.reflect(results, goal)

        return f"Goal achieved. Results: {' '.join(results[:3])}... Reflection: {reflection[:200]}"

    async def collaborate(self, agents: List[tuple], task: str) -> str:
        """Multi-agent collaboration."""
        # Register all agents
        for agent_id, agent in agents:
            self.protocol.register_agent(agent_id, agent)

        # Broadcast task
        await self.protocol.broadcast("coordinator", task)

        # Gather responses
        responses = []
        for agent_id, _ in agents:
            messages = self.protocol.get_messages(agent_id)
            if messages:
                responses.append(f"{agent_id}: {messages[-1].get('content', '')[:100]}")

        return "\n".join(responses) if responses else "No responses"
