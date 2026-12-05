"""GTM orchestration — LangGraph graphs that chain the platform's AI capabilities.

One platform, several capabilities, one control flow:
  - lead_pipeline:  discover -> research -> qualify -> draft (ends at the human review gate)
  - reply_pipeline: rule gate -> classify -> block / handoff / offer slots / book / answer
  - content_pipeline: propose ideas (ends at the team voting gate)

The capability code stays in core/ and agents/; these graphs only route
state between it. Tracing goes to LangSmith when LANGSMITH_TRACING is set.
"""
