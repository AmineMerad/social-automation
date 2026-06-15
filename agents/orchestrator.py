"""Orchestrator agent — receives goals, decomposes them, routes to sub-agents.

The orchestrator is the single entry point for all agent operations.
It does not execute work itself — it delegates to registered agents.
"""
from __future__ import annotations

import logging
from typing import Any

from agents.base import BaseAgent, AgentContext, AgentResult

log = logging.getLogger(__name__)


class OrchestratorAgent(BaseAgent):
    """Decomposes high-level goals into sub-tasks for registered agents."""

    name = "orchestrator"

    def __init__(self):
        self._agents: dict[str, BaseAgent] = {}

    def register(self, name: str, agent: BaseAgent) -> None:
        """Register a sub-agent by name."""
        self._agents[name] = agent
        log.info(f"Registered agent: {name}")

    def registered_agents(self) -> list[str]:
        return list(self._agents.keys())

    async def run_goal(self, goal: str, context: AgentContext | None = None) -> AgentResult:
        """Public entry point — plan, delegate, and collect results."""
        return await self.run(goal, context)

    async def plan(self, goal: str, context: AgentContext | None = None) -> list[dict]:
        """Decompose a goal into sub-tasks for registered agents.

        Simple keyword-based routing. Extensible to LLM-based decomposition.
        """
        goal_lower = goal.lower()
        tasks: list[dict] = []

        if "generate" in goal_lower or "create" in goal_lower:
            if "content_strategy" in self._agents:
                tasks.append({"agent": "content_strategy", "goal": goal, "order": 0})
            if "generation" in self._agents:
                tasks.append({"agent": "generation", "goal": goal, "order": 1})

        if "publish" in goal_lower:
            if "publishing" in self._agents:
                tasks.append({"agent": "publishing", "goal": goal, "order": 0})

        if "research" in goal_lower or "trend" in goal_lower or "idea" in goal_lower:
            if "research" in self._agents:
                tasks.append({"agent": "research", "goal": goal, "order": 0})

        if "reply" in goal_lower or "engage" in goal_lower or "comment" in goal_lower:
            if "engagement" in self._agents:
                tasks.append({"agent": "engagement", "goal": goal, "order": 0})

        if not tasks:
            tasks.append({"agent": "__direct__", "goal": goal, "order": 0})

        return tasks

    async def execute(self, plan: list[dict], context: AgentContext | None = None) -> list[AgentResult]:
        """Execute sub-tasks in order, collecting results into shared context."""
        if context is None:
            context = AgentContext(goal="")

        results: list[AgentResult] = []
        tasks = sorted(plan, key=lambda t: t.get("order", 0))

        for task in tasks:
            agent_name = task["agent"]
            if agent_name == "__direct__":
                results.append(AgentResult(success=True, data=task["goal"]))
                continue

            agent = self._agents.get(agent_name)
            if not agent:
                results.append(AgentResult(
                    success=False,
                    error=f"No agent registered: {agent_name}",
                ))
                continue

            context.previous_results = list(results)
            result = await agent.run(task["goal"], context)
            results.append(result)

        return results

    async def report(self, validated: list[AgentResult]) -> AgentResult:
        """Summarize all sub-task results into a single report."""
        successes = sum(1 for r in validated if r.success)
        failures = sum(1 for r in validated if not r.success)

        summary_parts = [f"{successes} succeeded, {failures} failed"]
        for i, r in enumerate(validated):
            status = "✅" if r.success else "❌"
            summary_parts.append(f"  {status} Task {i}: {r.summary or r.error or 'ok'}")

        return AgentResult(
            success=failures == 0,
            data=validated,
            summary="\n".join(summary_parts),
        )
