"""Base agent abstraction — all agents implement this contract."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentResult:
    """Structured output from any agent run."""
    success: bool
    data: Any = None
    error: str | None = None
    summary: str = ""


@dataclass
class AgentContext:
    """Shared context passed between agents during orchestration."""
    goal: str
    brand_context: str = ""
    research_data: dict = field(default_factory=dict)
    previous_results: list[AgentResult] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class BaseAgent:
    """Abstract base agent.

    Lifecycle:
      1. plan(goal, context) → decompose into steps
      2. execute(plan) → run each step with tools
      3. validate(result) → check output quality
      4. report(result) → return structured AgentResult
    """

    name: str = "base"

    async def run(self, goal: str, context: AgentContext | None = None) -> AgentResult:
        """Full lifecycle: plan → execute → validate → report."""
        try:
            plan = await self.plan(goal, context)
            result = await self.execute(plan, context)
            validated = await self.validate(result)
            return await self.report(validated)
        except Exception as e:
            return AgentResult(success=False, error=str(e))

    async def plan(self, goal: str, context: AgentContext | None = None) -> Any:
        """Decompose goal into actionable steps. Override in subclasses."""
        return {"goal": goal, "steps": []}

    async def execute(self, plan: Any, context: AgentContext | None = None) -> Any:
        """Execute the plan steps. Override in subclasses."""
        return plan

    async def validate(self, result: Any) -> Any:
        """Validate the execution output. Override for custom checks."""
        return result

    async def report(self, validated: Any) -> AgentResult:
        """Package the result. Override for custom formatting."""
        return AgentResult(success=True, data=validated)
