"""Seed demo data — for developing and demoing the UI without live API keys.

Creates a handful of clearly-fictional leads with realistic research structure
(facts with source URLs point to the (fictional) companies' sites), a couple of
drafts awaiting review, one live conversation, and one booked call.

NOT real research data — the real pipeline is `python main.py leads discover`.
Run:  python -m core.demo_seed
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from core import db
from core.config import settings


DEMO_LEADS = [
    {
        "name": "Verdant Home Goods", "domain": "verdanthomegoods.com",
        "contact_name": "Maya Chen", "contact_title": "Founder",
        "fit_score": 84, "status": "qualified",
        "rationale": "E-commerce brand scaling wholesale — needs monthly books across channels.",
        "facts": [
            {"fact": "Sells home goods direct-to-consumer online and via wholesale",
             "quote": "Now available in 40+ boutiques across the US",
             "source_url": "https://verdanthomegoods.com/wholesale"},
            {"fact": "Runs a Shopify storefront as the main sales channel",
             "quote": "Powered by Shopify",
             "source_url": "https://verdanthomegoods.com"},
            {"fact": "Hiring an operations manager who owns bookkeeping support",
             "quote": "Ops Manager (finance & inventory) — full-time, remote",
             "source_url": "https://verdanthomegoods.com/careers"},
            {"fact": "Launched a new retail pop-up program this year",
             "quote": "Our first pop-ups open this fall in Austin and Denver",
             "source_url": "https://verdanthomegoods.com/news"},
        ],
        "reasons": [
            {"reason": "Sells online via Shopify and grew into wholesale this year — multi-channel books", "weight": "high", "fact_indices": [0, 1], "source_url": "https://verdanthomegoods.com/wholesale", "quote": "Now available in 40+ boutiques across the US"},
            {"reason": "Hiring an ops manager with finance scope — finance load is growing", "weight": "medium", "fact_indices": [2], "source_url": "https://verdanthomegoods.com/careers", "quote": "Ops Manager (finance & inventory) — full-time, remote"},
            {"reason": "Opened retail pop-ups — more revenue streams to reconcile", "weight": "medium", "fact_indices": [3], "source_url": "https://verdanthomegoods.com/news", "quote": "Our first pop-ups open this fall in Austin and Denver"},
        ],
    },
    {
        "name": "Peak & Pine Apparel", "domain": "peakandpineapparel.com",
        "contact_name": "Dana Whitfield", "contact_title": "COO",
        "fit_score": 78, "status": "qualified",
        "rationale": "Raised a seed round and hiring a finance manager.",
        "facts": [
            {"fact": "Raised a $1.5M seed round led by Foundry Collective",
             "quote": "We're thrilled to announce our seed round",
             "source_url": "https://peakandpineapparel.com/blog/seed-round"},
            {"fact": "Sells outdoor apparel online, on Amazon and in 12 retail stores",
             "quote": "Shop online, on Amazon, or at one of our 12 stores",
             "source_url": "https://peakandpineapparel.com/about"},
            {"fact": "Hiring a finance manager",
             "quote": "Finance Manager — own our monthly close",
             "source_url": "https://peakandpineapparel.com/careers"},
        ],
        "reasons": [
            {"reason": "Recently raised a seed round — will be watched on clean financials", "weight": "high", "fact_indices": [0], "source_url": "https://peakandpineapparel.com/blog/seed-round", "quote": "We're thrilled to announce our seed round"},
            {"reason": "Three channels (own site, Amazon, 12 stores) — complex monthly books", "weight": "high", "fact_indices": [1], "source_url": "https://peakandpineapparel.com/about", "quote": "Shop online, on Amazon, or at one of our 12 stores"},
            {"reason": "Hiring a finance manager — growing finance function", "weight": "medium", "fact_indices": [2], "source_url": "https://peakandpineapparel.com/careers", "quote": "Finance Manager — own our monthly close"},
        ],
    },
    {
        "name": "Lumen Beverage Co.", "domain": "lumenbeverage.com",
        "contact_name": None, "contact_title": None,
        "fit_score": 52, "status": "qualified",
        "rationale": "E-commerce fit but small and little contactable info.",
        "facts": [
            {"fact": "Sells sparkling tea bundles online",
             "quote": "Build your 12-pack",
             "source_url": "https://lumenbeverage.com"},
            {"fact": "Expanding into grocery retail in 6 states",
             "quote": "Now in 240 grocery stores across 6 states",
             "source_url": "https://lumenbeverage.com/stockists"},
        ],
        "reasons": [
            {"reason": "Sells online and just expanded into retail — new channel complexity", "weight": "medium", "fact_indices": [1], "source_url": "https://lumenbeverage.com/stockists", "quote": "Now in 240 grocery stores across 6 states"},
        ],
    },
]


def seed() -> None:
    db.init_db()
    with db.Session() as s:
        if s.query(db.Lead).filter(db.Lead.source_of_truth == "demo-seed").count() > 0:
            print("Demo data already seeded — nothing to do")
            return

        leads = []
        for spec in DEMO_LEADS:
            facts = spec["facts"]
            lead = db.Lead(
                name=spec["name"], domain=spec["domain"],
                website_url=f"https://{spec['domain']}",
                contact_name=spec["contact_name"], contact_title=spec["contact_title"],
                contact_email=(f"{(spec['contact_name'] or 'contact').split()[0].lower()}@{spec['domain']}"),
                facts_json=json.dumps([
                    {**f, "source_title": f["source_url"],
                     "collected_at": datetime.now(timezone.utc).isoformat()} for f in facts
                ]),
                fit_score=spec["fit_score"],
                fit_reasons_json=json.dumps(spec["reasons"]),
                score_rationale=spec["rationale"],
                status=spec["status"],
                source_of_truth="demo-seed",
            )
            s.add(lead)
            leads.append(lead)

        s.commit()

        l1, l2, l3 = leads

        # draft awaiting review for lead 1
        s.add(db.EmailDraft(
            lead_id=l1.id,
            subject="Your wholesale launch is the easy part — the books behind it aren't",
            body=(
                "Hi Maya,\n\n"
                "Congratulations on the wholesale rollout — 40+ boutiques in under a year is real "
                "traction. We also saw the ops manager opening that covers finance and inventory; "
                "that role tends to inherit a lot of spreadsheet work.\n\n"
                "Ledgerwise does monthly bookkeeping for e-commerce brands: Shopify, wholesale and "
                "pop-ups reconciled into one clean P&L your investor updates can be built on.\n\n"
                "Worth a 30-minute call? No pitch deck, just your numbers.\n\n"
                "Team at Ledgerwise"
            ),
            grounding_json=json.dumps([
                {"claim": "40+ boutiques rollout", "fact_index": 0, "source_url": "https://verdanthomegoods.com/wholesale"},
                {"claim": "ops manager opening covering finance", "fact_index": 2, "source_url": "https://verdanthomegoods.com/careers"},
                {"claim": "pop-ups", "fact_index": 3, "source_url": "https://verdanthomegoods.com/news"},
            ]),
            rule_check_json=json.dumps({"no_price": True, "grounded": True, "not_blocked": True, "ok": True}),
            status="draft",
        ))

        # sent thread for lead 2 with a reply awaiting the agent
        thread = db.Thread(lead_id=l2.id, subject="Ledgerwise × Peak & Pine", status="open")
        s.add(thread)
        s.flush()
        s.add(db.EmailMessage(
            thread_id=thread.id, direction="out", sent_by="agent", status="sent",
            from_addr=settings.resend_from or "sales@ledgerwise.example",
            to_addr=f"{(l2.contact_name or 'x').split()[0].lower()}@{l2.domain}",
            subject="Ledgerwise × Peak & Pine",
            body=("Hi Dana,\n\nCongrats on the seed round. With your own site, Amazon and 12 stores, "
                  "one clean monthly close across all three channels is exactly what we do for outdoor "
                  "brands.\n\nOpen to a short call?\n\nTeam at Ledgerwise"),
        ))
        s.add(db.EmailMessage(
            thread_id=thread.id, direction="in", sent_by="prospect", status="sent",
            classification="booking_intent", confidence="0.92",
            body=("Thanks for reaching out. This is actually good timing — our finance manager starts "
                  "next month and a clean handoff would help. Let's set up a call."),
        ))
        s.add(db.EmailMessage(
            thread_id=thread.id, direction="out", sent_by="agent", status="drafted",
            classification="booking_intent", confidence="0.92",
            body=("Hi Dana,\n\nGreat — happy to make the handoff easy. Here are some times this week "
                  "(all ET):\n\n· Thursday, Dec 10 at 10:00 AM\n· Thursday, Dec 10 at 12:00 PM\n· "
                  "Friday, Dec 11 at 12:00 PM\n\nPick whichever suits and it's yours. If none work, "
                  "send me two times that do.\n\nTeam at Ledgerwise"),
        ))

        # booked call for lead 3
        future = datetime.now(timezone.utc) + timedelta(days=3)
        thread3 = db.Thread(lead_id=l3.id, subject="Ledgerwise × Lumen Beverage", status="booked")
        s.add(thread3)
        s.flush()
        s.add(db.BookedCall(
            thread_id=thread3.id, lead_id=l3.id,
            calcom_booking_id="demo-1", calcom_booking_uid="demo-booking-1",
            start_time=future, timezone="America/New_York",
            attendee_email=f"contact@{l3.domain}", title="Intro call with Ledgerwise",
        ))

        s.commit()
        print(f"Seeded {len(leads)} demo leads, 1 draft, 1 thread, 1 booked call")


if __name__ == "__main__":
    seed()
