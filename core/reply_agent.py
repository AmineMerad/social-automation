"""Import shim — reply_agent moved to agents/engagement_agent.py."""
from __future__ import annotations

import logging
import warnings

warnings.warn(
    "core.reply_agent is deprecated, use agents.engagement_agent instead",
    DeprecationWarning, stacklevel=2,
)

from agents.engagement_agent import process_post_comments  # noqa: E402, F401

log = logging.getLogger(__name__)
