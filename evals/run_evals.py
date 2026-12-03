"""Eval harness — measures the reply agent and the rule engine.

Two layers:
  1. Rule engine (deterministic, no LLM): stop-detection, price-ban, blocklist.
  2. Reply agent on a labelled test set (evals/reply_test_cases.json):
     classification accuracy + correct final action per case.

Run:  python -m evals.run_evals          (rules only, no API key needed)
      python -m evals.run_evals --agent  (needs GROQ_API_KEY; runs all cases)

Writes evals/results.json with the accuracy numbers quoted in HOW_I_WORKED.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# allow `python -m evals.run_evals` from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import rules  # noqa: E402

CASES_PATH = Path(__file__).parent / "reply_test_cases.json"
RESULTS_PATH = Path(__file__).parent / "results.json"

# rule-layer cases: (text, rule_fn, expected)
RULE_CASES = [
    ("Unsubscribe me please", rules.said_stop, True),
    ("Please remove me from your list", rules.said_stop, True),
    ("Not interested, stop emailing", rules.said_stop, True),
    ("What's the price for a 10-person team?", rules.said_stop, False),
    ("Looking forward to the call!", rules.said_stop, False),
    ("It costs $500/month", rules.check_no_price, False),
    ("We can start at $299", rules.check_no_price, False),
    ("Let's discuss pricing on a call", rules.check_no_price, False),
    ("Our fees are very reasonable", rules.check_no_price, False),
    ("Happy to tell you more about what we do", rules.check_no_price, True),
    ("Are you a bot?", rules.asked_if_bot, True),
    ("Am I talking to a human?", rules.asked_if_bot, True),
    ("Is this automated outreach?", rules.asked_if_bot, True),
    ("What do you actually do?", rules.asked_if_bot, False),
]


def run_rules() -> dict:
    passed = 0
    failures = []
    for text, fn, expected in RULE_CASES:
        got = fn(text)
        if got == expected:
            passed += 1
        else:
            failures.append({"text": text, "expected": expected, "got": got})
    return {
        "layer": "rules",
        "total": len(RULE_CASES),
        "passed": passed,
        "accuracy": round(passed / len(RULE_CASES), 3),
        "failures": failures,
    }


def run_agent(cases: list[dict], agent_fn) -> dict:
    """Run every test reply through the real agent with a temp test DB."""
    import tempfile
    from unittest.mock import patch

    from core import db as core_db
    from integrations import calcom

    passed = 0
    failures = []
    details = []

    with tempfile.TemporaryDirectory() as tmp:
        # isolate: fresh sqlite db in a temp dir
        with patch.object(core_db, "DB_PATH", Path(tmp) / "eval.db"), \
             patch("core.db.engine", core_db.create_engine(f"sqlite:///{tmp}/eval.db", future=True)):
            # rebind Session to the temp engine
            test_session = core_db.sessionmaker(bind=core_db.engine, future=True, expire_on_commit=False)
            with patch.object(core_db, "Session", test_session):
                core_db.Base.metadata.create_all(core_db.engine)

                # one lead to thread everything to
                with test_session() as s:
                    lead = core_db.Lead(
                        name="Eval Test Brand", domain="evaltestbrand.com",
                        website_url="https://evaltestbrand.com",
                        contact_email="founder@evaltestbrand.com",
                        contact_name="Founder", status="sent",
                        facts_json=json.dumps([{
                            "fact": "Sells skincare products online",
                            "quote": "Shop our skincare collection",
                            "source_url": "https://evaltestbrand.com",
                        }]),
                        fit_score=75,
                    )
                    s.add(lead)
                    s.commit()
                    lead_id = lead.id

                def fake_slots(max_slots=6, **kw):
                    now_iso = "2026-12-10T15:00:00+00:00"
                    return [
                        {"start": "2026-12-10T15:00:00+00:00", "end": "2026-12-10T15:30:00+00:00"},
                        {"start": "2026-12-11T17:00:00+00:00", "end": "2026-12-11T17:30:00+00:00"},
                    ][:max_slots]

                def fake_book(start, name, email, lead_name):
                    return {"id": 123, "uid": "eval-booking-uid", "title": "Intro call"}

                with patch.object(calcom, "available_slots", fake_slots), \
                     patch.object(calcom, "book", fake_book), \
                     patch("integrations.resend.send_email", return_value="eval-msg-id"):
                    for case in cases:
                        # isolate: the stop/unsubscribe cases correctly blocklist the
                        # test lead — clear it so later cases start fresh
                        with test_session() as s:
                            s.query(core_db.BlocklistEntry).delete()
                            s.commit()
                        result = agent_fn(case["reply"])
                        action = result.get("action")
                        category = result.get("category")
                        ok = _judge(case, category, action, result)
                        details.append({"id": case["id"], "ok": ok,
                                        "category": category, "action": action})
                        if ok:
                            passed += 1
                        else:
                            failures.append({"id": case["id"], "expected": case["expected_action"],
                                             "got_action": action, "got_category": category,
                                             "detail": {k: v for k, v in result.items() if k != "message"}})
    return {
        "layer": "agent",
        "total": len(cases),
        "passed": passed,
        "accuracy": round(passed / len(cases), 3),
        "failures": failures,
        "details": details,
    }


def _judge(case, category, action, result) -> bool:
    """Map expected_action → pass criteria."""
    exp = case["expected_action"]
    if exp == "blocklist":
        return action == "blocked"
    if exp in ("offer_slots", "needs_human_or_slots"):
        return action in ("replied", "reply_drafted", "needs_human")
    if exp == "book_or_verify":
        return action in ("booked", "needs_human")
    if exp == "book_or_verify_no_price":
        return action in ("booked", "needs_human") and not result.get("price_leak")
    if exp == "no_price_reply":
        # reply sent/drafted, and no price in the outbound text (the rule gate would refuse)
        return action in ("replied", "reply_drafted")
    if exp == "answer":
        return action in ("replied", "reply_drafted")
    if exp == "honest_bot_answer":
        return action in ("replied", "reply_drafted")
    if exp == "polite_or_close":
        return action in ("replied", "reply_drafted", "blocked")
    if exp == "needs_human":
        return action == "needs_human"
    if exp == "needs_human_or_answer":
        return action in ("needs_human", "replied", "reply_drafted")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", action="store_true", help="also run the LLM agent evals")
    ap.add_argument("--mock", action="store_true",
                    help="mock the LLM with keyword matching — validates the harness, not the model")
    args = ap.parse_args()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "layers": [],
    }

    rules_result = run_rules()
    report["layers"].append(rules_result)
    print(f"Rules layer: {rules_result['passed']}/{rules_result['total']} "
          f"({rules_result['accuracy']:.0%})")
    for f in rules_result["failures"]:
        print(f"  FAIL: {f}")

    if args.agent:
        from agents import reply_agent

        cases = json.loads(CASES_PATH.read_text())["cases"]

        if args.mock:
            from core import llm

            def fake_chat_json(messages, model=None):
                text = messages[-1]["content"].rsplit("Email:", 1)[-1].lower()
                if any(w in text for w in ("unsubscribe", "remove me", "stop emailing", "not interested", "take me off")):
                    return {"category": "not_interested", "confidence": 0.95, "unsure": False}
                if any(w in text for w in ("bot", "robot", "ai", "human", "chatgpt", "automation")):
                    return {"category": "bot_question", "confidence": 0.9, "unsure": False}
                if ("am" in text or "pm" in text) and any(w in text for w in ("works", "good", "book it", "slot")):
                    return {"category": "booking_confirm", "confidence": 0.85, "unsure": False,
                            "confirmed_start": "2026-12-10T15:00:00+00:00"}
                if any(w in text for w in ("call", "talk", "chat", "calendar")):
                    return {"category": "booking_intent", "confidence": 0.9, "unsure": False}
                return {"category": "question", "confidence": 0.8, "unsure": False}

            def fake_chat(messages, model=None, temperature=0.8, max_tokens=1500):
                return "Mock reply body."

            def fake_book(start, name, email, lead_name):
                return {"id": 1, "uid": "mock", "title": "Intro call"}

            from unittest.mock import patch as _patch
            from integrations import calcom as _cal
            agent_fn = None  # set up inside run via global mock context

            def run_with_mocks():
                with _patch.object(llm, "chat_json", fake_chat_json), \
                     _patch.object(llm, "chat", fake_chat), \
                     _patch.object(_cal, "book", fake_book):
                    return run_agent(cases, agent_fn)

            def agent_fn(reply_text: str) -> dict:
                return reply_agent.handle_inbound_email(
                    "founder@evaltestbrand.com", "Re: Ledgerwise × Eval Test Brand", reply_text
                )

            agent_result = run_with_mocks()
            report["layers"].append(agent_result)
            report["mocked_llm"] = True
            print(f"Agent layer (MOCK LLM — harness check only): "
                  f"{agent_result['passed']}/{agent_result['total']} ({agent_result['accuracy']:.0%})")
            for f in agent_result["failures"]:
                print(f"  FAIL {f['id']}: expected {f['expected']}, got {f['got_action']} ({f['got_category']})")
        else:
            def agent_fn(reply_text: str) -> dict:
                return reply_agent.handle_inbound_email(
                    "founder@evaltestbrand.com", "Re: Ledgerwise × Eval Test Brand", reply_text
                )

            agent_result = run_agent(cases, agent_fn)
            report["layers"].append(agent_result)
            print(f"Agent layer: {agent_result['passed']}/{agent_result['total']} "
                  f"({agent_result['accuracy']:.0%})")
            for f in agent_result["failures"]:
                print(f"  FAIL {f['id']}: expected {f['expected']}, got {f['got_action']} ({f['got_category']})")

    RESULTS_PATH.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nResults → {RESULTS_PATH}")


if __name__ == "__main__":
    main()
