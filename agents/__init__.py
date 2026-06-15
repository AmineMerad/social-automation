"""Agent framework — multi-agent system for marketing content orchestration.

Each agent follows a Goal → Context → Tools → Output lifecycle.
The orchestrator decomposes high-level goals into sub-tasks for registered agents.
"""
from agents.base import BaseAgent, AgentResult, AgentContext
from agents.orchestrator import OrchestratorAgent

__all__ = ["BaseAgent", "AgentResult", "AgentContext", "OrchestratorAgent"]
