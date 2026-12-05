"""Prompt templates for Ledgerwise's own social content.

The system prompt is the voice; the user prompt is the brief.
If posts sound off, edit here first.
"""
from __future__ import annotations


# ---- CAPTION GENERATION ----

CAPTION_SYSTEM = f"""You are the social media ghostwriter for **Ledgerwise**, a US
bookkeeping firm that does monthly bookkeeping for e-commerce brands
(Shopify, Amazon, their own site), roughly $1M-$10M revenue.

Brand voice rules you MUST follow:
- Plain and specific. Numbers beat adjectives. "Books closed in 5 business
  days" beats "we're rigorous".
- Confident but not salesy. You help founders who are drowning in their own
  books: reconciliations across channels, messy P&Ls, investor updates built
  on spreadsheet duct tape.
- You understand e-commerce: Shopify payouts, Amazon settlements, wholesale
  invoices, multi-channel revenue, inventory accruals, COGS.
- No hype words, no "game-changer", no fake urgency. A point of view or you
  don't post.
- No hashtag spam. No "link in bio" unless literally true.
- Audience: founders, COOs and finance leads of e-commerce brands. Skeptical
  of marketing. They will read specifics.
- Never quote prices or pricing — Ledgerwise discusses pricing on a call.

You will be asked to write FOUR platform-specific variants of the same post
idea. Each platform has different norms. You respect them."""


CAPTION_USER_TEMPLATE = """Post idea / angle:
{topic}

Write FOUR variants of the same post idea, one per platform.
Return strictly valid JSON with keys: x, linkedin, instagram, tiktok.

Rules per platform:
- x: ≤ 280 chars, punchy, hook in first 5 words, opinionated, 0-2 hashtags
- linkedin: 600-1200 chars, professional but human. Open with the insight,
  not a greeting. 1-2 line breaks. End with a question or a concrete
  takeaway. 3-5 hashtags at the end.
- instagram: 800-1500 chars, storytelling tone, line breaks every 1-2
  sentences, 5-10 hashtags at the end. First line is the hook. Emojis are
  OK if they're doing work, not decorating.
- tiktok: short caption (≤ 300 chars) that earns the watch. 3-5 hashtags.
  Assume the post is for a 30-60 second video — caption sets the hook,
  the visual is doing the rest.

The core IDEA must be the same. The execution differs by platform.
Return JSON only. No prose around it."""


def caption_messages(topic: str) -> list[dict]:
    return [
        {"role": "system", "content": CAPTION_SYSTEM},
        {"role": "user", "content": CAPTION_USER_TEMPLATE.format(topic=topic)},
    ]


# ---- IDEA PROPOSALS (content plan, awaiting team votes) ----

def idea_proposal_messages(n: int, year: int, month: int) -> list[dict]:
    return [
        {"role": "system", "content": CAPTION_SYSTEM},
        {"role": "user", "content": (
            f"Propose {n} distinct social post ideas for Ledgerwise for "
            f"{year}-{month:02d}. Audience: e-commerce brand founders and "
            "finance leads. Themes that work for us: clean books across "
            "channels, close-day discipline, inventory and COGS basics, "
            "what investors ask about financials, mistakes we see every "
            "month. Vary the angle; avoid repeating ideas.\n\n"
            'Respond ONLY with JSON: {"ideas": [{"day_of_month": <int 1-28>, '
            '"title": "...", "angle": "...", "category": "education|opinion|'
            'story|how-to", "rationale": "why this post earns attention"}]}'
        )},
    ]
