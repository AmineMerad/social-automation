"""Compliance rules — enforced in code, not just in prompts.

The five client rules map to functions here that run on every draft and
before every send. A send that fails any check is refused.
"""
from __future__ import annotations

import json
import re

from core import db
from core.config import settings

# Rule 1: never quote a price. Catches $ amounts, "pricing", tiers, rates.
PRICE_PATTERNS = [
    r"\$\s?\d",                     # any dollar amount
    r"\b\d+\s?(?:dollars|USD|per month|/mo|/month)\b",
    r"\b(?:pricing|price|prices|rate|rates|fee|fees|tier|package)\b",
    r"\bstarting at\b",
    r"\bfor as low as\b",
    r"\bfree trial\b",
]
BLOCKED_RE = re.compile("|".join(PRICE_PATTERNS), re.IGNORECASE)

# Rule 3: someone said stop. Detect it in any inbound message.
STOP_PATTERNS = re.compile(
    r"\b(?:unsubscribe|stop emailing|stop contact(?:ing| me)?|remove me|"
    r"take me off|do not contact|don't contact|no longer interested|"
    r"not interested|opt.?out|mailing list)\b",
    re.IGNORECASE,
)

# Rule 4: asked if we're a bot.
BOT_QUESTION_PATTERNS = re.compile(
    r"\b(?:are you (?:a )?(?:bot|robot|ai|human|real person|chatgpt|gpt)|"
    r"am i talking to (?:a )?(?:bot|robot|ai|human|real person)|"
    r"is this (?:a )?(?:bot|automated|ai))\b",
    re.IGNORECASE,
)


def check_no_price(text: str) -> bool:
    """True if text is free of any price/pricing language."""
    return BLOCKED_RE.search(text or "") is None


def said_stop(text: str) -> bool:
    return STOP_PATTERNS.search(text or "") is not None


def asked_if_bot(text: str) -> bool:
    return BOT_QUESTION_PATTERNS.search(text or "") is not None


def is_blocked(email_or_domain: str) -> bool:
    """Rule 3 check: is this email / its domain on the blocklist?"""
    if not email_or_domain:
        return False
    value = email_or_domain.strip().lower()
    if "@" in value:
        domain = value.split("@")[-1]
    else:
        domain = value
    with db.Session() as s:
        hits = (
            s.query(db.BlocklistEntry)
            .filter(db.BlocklistEntry.pattern.in_([value, f"@{domain}", domain]))
            .all()
        )
        return len(hits) > 0


def block(email_or_domain: str, reason: str, thread_id: int | None = None) -> None:
    """Rule 3 action: add to the blocklist permanently."""
    value = email_or_domain.strip().lower()
    domain = value.split("@")[-1] if "@" in value else value
    with db.Session() as s:
        for pattern in filter(None, {value, f"@{domain}"}):
            exists = s.query(db.BlocklistEntry).filter_by(pattern=pattern).first()
            if not exists:
                s.add(db.BlocklistEntry(
                    pattern=pattern, reason=reason, source_thread_id=thread_id,
                ))
        s.commit()
    db.log_agent_event("blocklist", thread_id=thread_id,
                       summary=f"Blocked {value}: {reason}")


def check_grounding(grounding_json: str) -> bool:
    """Rule 2: every claim in a draft maps to a research fact with a source."""
    try:
        items = json.loads(grounding_json or "[]")
    except json.JSONDecodeError:
        return False
    if not items:
        return False
    for item in items:
        if not item.get("source_url"):
            return False
    return True


def run_draft_checks(subject: str, body: str, grounding_json: str,
                     to_email: str) -> dict:
    """All pre-send checks for an outbound email. Returns report + ok flag."""
    results = {
        "no_price": check_no_price(f"{subject}\n{body}"),
        "grounded": check_grounding(grounding_json),
        "not_blocked": not is_blocked(to_email),
    }
    results["ok"] = all(results.values())
    return results


def confidence_ok(confidence: float | None) -> bool:
    return (
        confidence is not None
        and confidence >= settings.leadgen_confidence_threshold
    )
