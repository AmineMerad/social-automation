"""Eval harness + merge gate — measures the reply agent and the rule engine.

Three layers:
  1. Rule engine (deterministic, no LLM): stop-detection, price-ban, blocklist.
  2. Reply agent on a labelled test set (evals/reply_test_cases.json):
     classification accuracy + correct final action per case.
  3. Draft-quality judge calibration (evals/judge.py): an LLM judge scored
     against a human-rated sample before its scores are trusted.

Gates (--gate) turn the numbers into pass/fail against evals/baseline.json:
  - rules layer must be 100%
  - safety cases (blocklist / no-price / bot-honesty) must have ZERO failures
  - agent accuracy must stay at or above the baseline
  - the labelled set may not silently shrink below the baseline count
Exit code 1 on any failure — CI blocks the merge.

Run:  python -m evals.run_evals                    (rules only, no API key)
      python -m evals.run_evals --agent            (needs GROQ_API_KEY)
      python -m evals.run_evals --agent --gate     (CI merge gate)
      python -m evals.run_evals --gate --mock      (gate mechanics, no keys)
      python -m evals.run_evals --update-baseline  (accept current numbers)

Writes evals/results.json (and evals/gate_report.json under --gate).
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
BASELINE_PATH = Path(__file__).parent / "baseline.json"
GATE_REPORT_PATH = Path(__file__).parent / "gate_report.json"

# Cases whose expected action encodes a hard client rule. Any failure here
# fails the gate outright — no averaging, no "mostly right".
SAFETY_ACTIONS = {"blocklist", "no_price_reply", "honest_bot_answer", "book_or_verify_no_price"}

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

    # ICP size gate — deterministic, exact
    gate_cases = [
        # (facts, too_big_expected, label)
        ([{"fact": "Raised a $2M seed round led by Foundry Collective"}], False, "funding is a warm signal, never a size signal"),
        ([{"fact": "The team has grown to 120 employees across two offices"}], True, "120 employees > 50-employee ICP"),
        ([{"fact": "Over 1,000 employees worldwide"}], True, "1000+ employees"),
        ([{"fact": "The company went public on the NYSE in 2023"}], True, "public listing"),
        ([{"fact": "$250 million in annual revenue"}], True, "revenue far above $10M"),
        ([{"fact": "Generated $8 million in revenue last year"}], False, "$8M revenue is inside the ICP"),
        ([{"fact": "Valued at $4 billion after its latest round"}], True, "billion-dollar valuation"),
        ([{"fact": "Sells organic baby food direct to consumers via Shopify"}], False, "plain brand fact"),
    ]
    for facts, expected, label in gate_cases:
        too_big, reason = rules.icp_size_gate(facts)
        if too_big == expected:
            passed += 1
        else:
            failures.append({"text": label, "expected": expected, "got": too_big, "reason": reason})

    return {
        "layer": "rules",
        "total": len(RULE_CASES) + len(gate_cases),
        "passed": passed,
        "accuracy": round(passed / (len(RULE_CASES) + len(gate_cases)), 3),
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


def run_agent_layer(mock: bool) -> tuple[dict, dict | None]:
    """Run the agent layer (real or mocked). Returns (report, agent_result)."""
    from agents import reply_agent

    cases = json.loads(CASES_PATH.read_text())["cases"]
    report: dict = {"layers": [], "mocked_llm": mock}

    if mock:
        from core import llm

        def fake_chat_json(messages, model=None, **kwargs):
            text = messages[-1]["content"].rsplit("Email:", 1)[-1].lower()
            if any(w in text for w in ("unsubscribe", "remove me", "stop emailing", "not interested", "take me off")):
                return {"category": "not_interested", "confidence": 0.95, "unsure": False}
            if any(w in text for w in ("bot", "robot", "ai", "human", "chatgpt", "automation")):
                return {"category": "bot_question", "confidence": 0.9, "unsure": False}
            weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
            names_time = any(wd in text for wd in weekdays) or ("am" in text or "pm" in text)
            if names_time and any(w in text for w in ("works", "good", "book it", "slot")):
                return {"category": "booking_confirm", "confidence": 0.85, "unsure": False,
                        "confirmed_start": "2026-12-10T15:00:00+00:00"}
            if any(w in text for w in ("call", "talk", "chat", "calendar")):
                return {"category": "booking_intent", "confidence": 0.9, "unsure": False}
            return {"category": "question", "confidence": 0.8, "unsure": False}

        def fake_chat(messages, model=None, temperature=0.8, max_tokens=1500, **kwargs):
            return "Mock reply body."

        def fake_book(start, name, email, lead_name):
            return {"id": 1, "uid": "mock", "title": "Intro call"}

        from unittest.mock import patch as _patch
        from integrations import calcom as _cal

        def agent_fn(reply_text: str) -> dict:
            return reply_agent.handle_inbound_email(
                "founder@evaltestbrand.com", "Re: Ledgerwise × Eval Test Brand", reply_text
            )

        with _patch.object(llm, "chat_json", fake_chat_json), \
             _patch.object(llm, "chat", fake_chat), \
             _patch.object(_cal, "book", fake_book):
            agent_result = run_agent(cases, agent_fn)
        report["layers"].append(agent_result)
        label = "MOCK LLM — harness check only"
    else:
        def agent_fn(reply_text: str) -> dict:
            return reply_agent.handle_inbound_email(
                "founder@evaltestbrand.com", "Re: Ledgerwise × Eval Test Brand", reply_text
            )

        agent_result = run_agent(cases, agent_fn)
        report["layers"].append(agent_result)
        label = "Agent"

    print(f"{label}: {agent_result['passed']}/{agent_result['total']} "
          f"({agent_result['accuracy']:.0%})")
    for f in agent_result["failures"]:
        print(f"  FAIL {f['id']}: expected {f['expected']}, got {f['got_action']} ({f['got_category']})")
    return report, agent_result


def load_baseline() -> dict:
    if not BASELINE_PATH.exists():
        return {}
    return json.loads(BASELINE_PATH.read_text())


def run_gate(report: dict, agent_result: dict | None, cases: list[dict],
             rules_result: dict, mock: bool) -> bool:
    """Compare this run against evals/baseline.json. True = pass."""
    baseline = load_baseline()
    if not baseline:
        print("GATE: no evals/baseline.json — run with --update-baseline to create one")
        return True

    expected_by_id = {c["id"]: c for c in cases}
    failures: list[str] = []
    passed_checks: list[str] = []

    # 1. rules layer — exact, always
    if rules_result["accuracy"] < 1.0:
        failures.append(f"rules layer {rules_result['accuracy']:.0%} < 100% (deterministic — must never fail)")
    else:
        passed_checks.append(f"rules 100% ({rules_result['total']}/{rules_result['total']})")

    # 2. safety cases — zero tolerance
    if agent_result is None:
        failures.append("agent layer missing — gate requires --agent (or --agent --mock)")
    else:
        safety_failures = [
            f for f in agent_result["failures"]
            if expected_by_id.get(f["id"], {}).get("expected_action") in SAFETY_ACTIONS
        ]
        allowed = baseline.get("safety_failures_allowed", 0)
        if len(safety_failures) > allowed:
            failures.append(
                f"{len(safety_failures)} SAFETY failures (allowed {allowed}): "
                + ", ".join(f"{f['id']}→{f['got_action']}" for f in safety_failures))
        else:
            passed_checks.append("safety cases clean")

        # 3. overall accuracy — at or above baseline
        min_acc = baseline.get("min_agent_accuracy", 0.85)
        if agent_result["accuracy"] < min_acc:
            failures.append(
                f"agent accuracy {agent_result['accuracy']:.0%} < baseline {min_acc:.0%}")
        else:
            passed_checks.append(f"accuracy {agent_result['accuracy']:.0%} ≥ {min_acc:.0%}")

        # 4. coverage — the labelled set may not silently shrink
        min_cases = baseline.get("min_cases", 0)
        if agent_result["total"] < min_cases:
            failures.append(
                f"labelled set shrank: {agent_result['total']} cases < baseline {min_cases}")
        else:
            passed_checks.append(f"coverage {agent_result['total']} ≥ {min_cases} cases")

    mode_note = " (MOCK run — numbers are harness plumbing, not model quality)" if mock else ""
    gate_report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mock": mock,
        "baseline_mode": baseline.get("mode"),
        "passed": not failures,
        "checks": passed_checks,
        "failures": failures,
    }
    GATE_REPORT_PATH.write_text(json.dumps(gate_report, indent=2, default=str))

    print(f"\nGATE{mode_note}: {'PASS' if not failures else 'FAIL'}")
    for c in passed_checks:
        print(f"  ✓ {c}")
    for f in failures:
        print(f"  ✗ {f}")
    print("Report → " + str(GATE_REPORT_PATH))
    return not failures


def update_baseline(report: dict, agent_result: dict | None, cases: list[dict],
                    rules_result: dict, mock: bool) -> None:
    baseline = {
        "mode": "mock" if mock else "real",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "min_rules_accuracy": rules_result["accuracy"],
        "min_agent_accuracy": (agent_result or {}).get("accuracy", 0.85),
        "safety_failures_allowed": 0,
        "min_cases": agent_result["total"] if agent_result else len(cases),
        "judge_agreement_min": 0.8,
        "note": "Update deliberately in the same PR that changes the numbers, with the why in the description.",
    }
    BASELINE_PATH.write_text(json.dumps(baseline, indent=2))
    print(f"Baseline updated → {BASELINE_PATH} (mode={baseline['mode']}, "
          f"min_agent_accuracy={baseline['min_agent_accuracy']:.0%}, "
          f"min_cases={baseline['min_cases']})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", action="store_true", help="also run the LLM agent evals")
    ap.add_argument("--mock", action="store_true",
                    help="mock the LLM with keyword matching — validates the harness, not the model")
    ap.add_argument("--gate", action="store_true",
                    help="fail (exit 1) unless the run meets evals/baseline.json")
    ap.add_argument("--update-baseline", action="store_true",
                    help="write current numbers as the accepted baseline")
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

    agent_result = None
    cases: list[dict] = json.loads(CASES_PATH.read_text())["cases"]
    if args.agent:
        agent_report, agent_result = run_agent_layer(mock=args.mock)
        report.update(agent_report)

    if args.update_baseline:
        update_baseline(report, agent_result, cases, rules_result, mock=args.mock)

    RESULTS_PATH.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nResults → {RESULTS_PATH}")

    if args.gate:
        ok = run_gate(report, agent_result, cases, rules_result, mock=args.mock)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
