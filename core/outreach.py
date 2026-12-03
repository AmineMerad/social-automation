"""Outreach — grounded first-email drafting, human approval, guarded send.

Drafting rule: every factual claim in the draft is mapped to a research fact
(grounding list). The compliance check in core/rules.py refuses to send
drafts that name prices, lack sources, or target a blocked address.

A draft only goes out after a human approves it in the dashboard.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from core import db, rules, llm
from core.config import settings
from core.ledgerwise import WHO_WE_ARE, TARGET_PROFILE, RULES, DRAFT_STYLE
from integrations import resend

log = logging.getLogger(__name__)

DRAFT_PROMPT = """You write cold first emails for Ledgerwise, a US bookkeeping
firm for e-commerce brands. They do monthly bookkeeping: books kept clean
across Shopify, Amazon, wholesale and own-site, clean P&L, numbers the owner
can read.

{rules}

Write a first email to the contact below. Use ONLY the researched facts.
Every factual claim about their company must come from those facts. If you
cannot ground a sentence in a fact, don't write it. Never mention price or
pricing (they discuss it on a call).

{style}

Contact: {contact_name} ({contact_title}), {company} — {domain}

Researched facts (each with source):
{facts_block}

Respond ONLY with JSON:
{{"subject": "...",
  "body": "plain text email, sign-off as 'Team at Ledgerwise'",
  "grounding": [{{"claim": "the factual claim you made", "fact_index": <int>}}]}}"""


def draft_first_email(lead_id: int) -> db.EmailDraft | None:
    """Generate a grounded draft for a qualified lead. Status=draft (human reviews)."""
    with db.Session() as s:
        lead = s.get(db.Lead, lead_id)
        if not lead:
            return None
        facts = json.loads(lead.facts_json or "[]")
        contact_name = lead.contact_name or "there"
        contact_title = lead.contact_title or "founder"

        result = llm.chat_json([
            {"role": "system", "content": "You write short B2B cold emails. Respond ONLY with JSON."},
            {"role": "user", "content": DRAFT_PROMPT.format(
                rules=RULES,
                style=DRAFT_STYLE,
                contact_name=contact_name,
                contact_title=contact_title,
                company=lead.name,
                domain=lead.domain,
                facts_block="\n".join(
                    f"[fact {i}] {f['fact']} (source: {f['source_url']}, quote: \"{f['quote']}\")"
                    for i, f in enumerate(facts)
                ),
            )},
        ])

        body = result.get("body", "").strip()
        subject = (result.get("subject") or "").strip()
        if not body or not subject:
            log.warning(f"Empty draft for lead {lead_id}")
            return None

        grounding = []
        for g in result.get("grounding", []):
            idx = g.get("fact_index")
            if isinstance(idx, int) and 0 <= idx < len(facts):
                grounding.append({
                    "claim": g.get("claim", ""),
                    "fact_index": idx,
                    "source_url": facts[idx]["source_url"],
                })

        checks = rules.run_draft_checks(subject, body, json.dumps(grounding),
                                        lead.contact_email or lead.domain)
        draft = db.EmailDraft(
            lead_id=lead_id, subject=subject, body=body,
            grounding_json=json.dumps(grounding),
            rule_check_json=json.dumps(checks),
            status="draft",
        )
        lead.status = "awaiting_approval"
        lead.updated_at = datetime.now(timezone.utc)
        s.add(draft)
        s.commit()
        s.refresh(draft)
        db.log_agent_event("draft", lead_id=lead_id,
                           summary=f"Drafted email for {lead.name} (checks ok={checks['ok']})",
                           detail={"subject": subject, "checks": checks})
        return draft


def approve_draft(draft_id: int, approver: str = "sales",
                  edited_subject: str | None = None,
                  edited_body: str | None = None) -> dict:
    """Human approves (optionally edits). Sends immediately. Refused on rule violation."""
    with db.Session() as s:
        draft = s.get(db.EmailDraft, draft_id)
        if not draft or draft.status not in ("draft", "rejected"):
            return {"ok": False, "error": "draft not reviewable"}
        lead = s.get(db.Lead, draft.lead_id)

        subject = edited_subject if edited_subject is not None else draft.subject
        body = edited_body if edited_body is not None else draft.body

        grounding = draft.grounding_json if edited_body is None else _reground(body, lead)
        checks = rules.run_draft_checks(subject, body, grounding,
                                        lead.contact_email or lead.domain)
        if not checks["ok"]:
            draft.rule_check_json = json.dumps(checks)
            s.commit()
            db.log_agent_event("draft", lead_id=lead.id,
                               summary=f"Send refused (rule check failed): {checks}")
            return {"ok": False, "checks": checks}

        to_addr = lead.contact_email or f"contact@{lead.domain}"
        html = resend.to_html(body)
        try:
            message_id = resend.send_email(to_addr, subject, html)
        except resend.ResendError as e:
            log.error(f"Resend send failed: {e}")
            return {"ok": False, "error": str(e)}

        thread = db.Thread(lead_id=lead.id, subject=subject, external_id=message_id)
        s.add(thread)
        s.flush()
        s.add(db.EmailMessage(
            thread_id=thread.id, direction="out",
            from_addr=settings.resend_from, to_addr=to_addr,
            subject=subject, body=body, sent_by="agent",
            auto_sent=False,
        ))
        draft.status = "sent"
        draft.edited_body = edited_body
        draft.approved_by = approver
        draft.approved_at = datetime.now(timezone.utc)
        draft.sent_at = datetime.now(timezone.utc)
        draft.resend_email_id = message_id
        lead.status = "sent"
        lead.updated_at = datetime.now(timezone.utc)
        s.commit()
        db.log_agent_event("outreach", lead_id=lead.id, thread_id=thread.id,
                           summary=f"Sent first email to {to_addr} (approved by {approver})")
        return {"ok": True, "thread_id": thread.id, "message_id": message_id}


def _reground(body: str, lead: db.Lead) -> str:
    """After human edits, re-check each sentence against stored facts.

    A human edit relaxes nothing: claims that no longer map to a fact are
    dropped from grounding, which fails the grounded check.
    """
    facts = json.loads(lead.facts_json or "[]")
    result = llm.chat_json([
        {"role": "system", "content": "You verify factual claims. Respond ONLY with JSON."},
        {"role": "user", "content":
            "Check each factual claim in this email against the researched facts. "
            "A claim is grounded only if a fact clearly supports it. Ignore "
            "sentences about Ledgerwise itself or polite fillers.\n\n"
            "Email:\n" + body + "\n\nFacts:\n" + "\n".join(
                f"[fact {i}] {f['fact']}" for i, f in enumerate(facts)
            ) + '\n\nRespond ONLY with JSON: {"grounding": [{"claim": "...", "fact_index": <int>}]}',
        },
    ])
    grounding = []
    for g in result.get("grounding", []):
        idx = g.get("fact_index")
        if isinstance(idx, int) and 0 <= idx < len(facts):
            grounding.append({"claim": g.get("claim", ""), "fact_index": idx,
                              "source_url": facts[idx]["source_url"]})
    return json.dumps(grounding)


def reject_draft(draft_id: int, note: str = "") -> dict:
    with db.Session() as s:
        draft = s.get(db.EmailDraft, draft_id)
        if not draft:
            return {"ok": False, "error": "not found"}
        draft.status = "rejected"
        draft.human_note = note
        s.commit()
        db.log_agent_event("draft", lead_id=draft.lead_id,
                           summary=f"Draft rejected by human: {note}")
        return {"ok": True}


def drafts_pending() -> list[db.EmailDraft]:
    with db.Session() as s:
        return s.query(db.EmailDraft).filter(db.EmailDraft.status == "draft").all()
