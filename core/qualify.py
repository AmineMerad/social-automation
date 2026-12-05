"""Qualification — score a researched lead 0-100 with sourced reasons.

Scoring is LLM-assisted but constrained: every reason must cite a stored
research fact (source_url + quote). Reasons without a source are dropped.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from core import db, llm, rules
from core.ledgerwise import TARGET_PROFILE, GOOD_REASON_TO_REACH_OUT

log = logging.getLogger(__name__)

SCORING_PROMPT = """You qualify leads for Ledgerwise, a US bookkeeping firm doing
monthly bookkeeping for e-commerce brands ($1M-$10M revenue, 5-50 employees).

Ideal customer profile:
{profile}

Signals that make a lead warmer right now:
{signals_desc}

Here is everything we researched about the candidate. Facts were scraped from
their website; each has a source.

{facts_block}

Score how well this company fits the ideal customer profile, 0-100:
- 0-39: not a fit (wrong business model, size, region, or not a real product brand)
- 40-69: partial fit (close but missing something important)
- 70-100: strong fit (e-commerce selling online, plausible size, contactable)

The size boundary is hard: a company whose facts show it is well above
5-50 employees or far above $10M revenue must score 0-39, never 40+.
Every reason MUST reference one or more fact indices. Do not invent facts.
If there is not enough information to judge a dimension, say so in a reason
citing the closest fact.

Respond ONLY with JSON:
{{"score": <int 0-100>,
  "reasons": [{{"reason": "...", "weight": "high|medium|low", "fact_indices": [<int>, ...]}}],
  "disqualify": true/false,
  "rationale": "one sentence summary"}}"""


def _facts_block(facts: list[dict]) -> str:
    lines = []
    for i, f in enumerate(facts):
        lines.append(
            f"[fact {i}] {f['fact']}  (source: {f['source_url']}, quote: \"{f['quote']}\")"
        )
    return "\n".join(lines)


def qualify_lead(lead_id: int) -> db.Lead | None:
    """Score one lead. Stores reasons, each linked back to fact indices."""
    with db.Session() as s:
        lead = s.get(db.Lead, lead_id)
        if not lead:
            return None
        facts = json.loads(lead.facts_json or "[]")
        if not facts:
            lead.status = "disqualified"
            lead.disqualification_note = "no researched facts — cannot ground claims"
            s.commit()
            return lead

        # Rule 0 — ICP size gate runs before the LLM: loud out-of-ICP signals
        # are a code decision, not a scoring opinion.
        too_big, reason = rules.icp_size_gate(facts)
        if too_big:
            lead.status = "disqualified"
            lead.fit_score = 0
            lead.disqualification_note = reason
            lead.updated_at = datetime.now(timezone.utc)
            s.commit()
            db.log_agent_event("qualify", lead_id=lead.id,
                               summary=f"Disqualified {lead.name}: size gate ({reason})")
            return lead

        result = llm.chat_json([
            {"role": "system", "content": "You qualify B2B leads. Respond ONLY with JSON."},
            {"role": "user", "content": SCORING_PROMPT.format(
                profile=TARGET_PROFILE,
                signals_desc=GOOD_REASON_TO_REACH_OUT,
                facts_block=_facts_block(facts),
            )},
        ])

        raw_reasons = result.get("reasons", [])
        reasons = []
        for r in raw_reasons:
            indices = [i for i in (r.get("fact_indices") or []) if isinstance(i, int) and 0 <= i < len(facts)]
            if not indices:
                continue  # unsourced reason — dropped (rule 2)
            reasons.append({
                "reason": r.get("reason", ""),
                "weight": r.get("weight", "medium"),
                "fact_indices": indices,
                "source_url": facts[indices[0]]["source_url"],
                "quote": facts[indices[0]]["quote"],
            })

        score = max(0, min(100, int(result.get("score", 0))))
        lead.fit_score = score
        lead.fit_reasons_json = json.dumps(reasons)
        lead.score_rationale = result.get("rationale", "")
        lead.status = "qualified" if score >= 40 and not result.get("disqualify") else "disqualified"
        if lead.status == "disqualified":
            lead.disqualification_note = result.get("rationale", "score too low")
        lead.updated_at = datetime.now(timezone.utc)
        s.commit()
        db.log_agent_event("qualify", lead_id=lead.id,
                           summary=f"Scored {lead.name}: {score}/100, {len(reasons)} sourced reasons",
                           detail={"score": score, "reasons": reasons})
        return lead


def qualified_leads() -> list[db.Lead]:
    with db.Session() as s:
        return s.query(db.Lead).filter(
            db.Lead.status == "qualified", db.Lead.fit_score.isnot(None)
        ).order_by(db.Lead.fit_score.desc()).all()
