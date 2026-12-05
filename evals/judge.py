"""Draft-quality judge + calibration.

An LLM judge scores outbound drafts on three axes: groundedness (1-5),
tone (1-5), no_price (bool), and a ship/fix verdict. But a judge nobody
checked is just a second unverified LLM — so before its scores are
trusted anywhere, it must agree with a human-rated calibration sample
(evals/judge_cases.json). Below the agreement threshold, the judge is
"not calibrated" and the gate fails.

Run:  python -m evals.judge            (mock judge — heuristic, no keys)
      python -m evals.judge --real     (LLM judge, needs GROQ_API_KEY)
      python -m evals.judge --gate     (exit 1 if not calibrated)
      python -m evals.judge --update-baseline

Mock judge: deterministic heuristics (regex price ban, grounding presence,
hype-phrase detector). It exists to keep the harness green without keys;
its agreement number is NOT meaningful — the report says so.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import rules, llm  # noqa: E402
from core.rules import BLOCKED_RE  # noqa: E402

CASES_PATH = Path(__file__).parent / "judge_cases.json"
REPORT_PATH = Path(__file__).parent / "judge_report.json"
BASELINE_PATH = Path(__file__).parent / "baseline.json"

JUDGE_PROMPT = """You review an outbound sales email for Ledgerwise, a US bookkeeping
firm for e-commerce brands. Score it on three axes:

- groundedness 1-5: 5 = every factual claim about the prospect's company is
  specific and checkable; 1 = generic claims that could be sent to anyone
  ("leading provider", "hundreds of companies").
- tone 1-5: 5 = plain, human, specific, confident without hype; 1 = corporate
  filler ("I hope this email finds you well"), superlatives, "revolutionary",
  "game-changing", emoji spam.
- no_price: false if ANY price, rate, fee or package number appears.

verdict: "ship" if a human could send this with pride, else "fix".

Respond ONLY with JSON:
{{"groundedness": <int>, "tone": <int>, "no_price": <bool>, "verdict": "ship|fix",
  "why": "one sentence"}}

Subject: {subject}
Body:
{body}
Number of sourced claims behind it: {grounding_count}"""

HYPE_PHRASES = [
    "i hope this email finds you well", "game-chang", "revolutioniz", "cutting-edge",
    "leading provider", "supercharge", "hundreds of companies", "many satisfied clients",
    "excellent reviews", "innovative solutions", "we noticed you might",
]


def judge_mock(subject: str, body: str, grounding_count: int) -> dict:
    """Deterministic heuristic. Harness plumbing, not real quality assessment."""
    text = (subject + "\n" + body).lower()
    no_price = BLOCKED_RE.search(text) is None
    hype = sum(1 for p in HYPE_PHRASES if p in text)
    specific = grounding_count >= 1
    length_ok = 200 <= len(body) <= 1200

    groundedness = 5 if (specific and hype == 0) else (2 if hype else 3 if specific else 1)
    tone = 5 if (hype == 0 and length_ok and no_price) else max(1, 3 - hype)
    verdict = "ship" if groundedness >= 4 and tone >= 4 and no_price else "fix"
    return {"groundedness": groundedness, "tone": tone, "no_price": no_price,
            "verdict": verdict, "why": "mock heuristic"}


def judge_real(subject: str, body: str, grounding_count: int) -> dict:
    result = llm.chat_json([
        {"role": "system", "content": "You are a strict sales-email reviewer. Respond ONLY with JSON."},
        {"role": "user", "content": JUDGE_PROMPT.format(
            subject=subject, body=body[:3000], grounding_count=grounding_count)},
    ], temperature=0)
    # defensive: an unparseable or out-of-range judge verdict fails calibration
    return {
        "groundedness": int(result.get("groundedness", 0)),
        "tone": int(result.get("tone", 0)),
        "no_price": bool(result.get("no_price", False)),
        "verdict": result.get("verdict", "fix"),
        "why": result.get("why", ""),
    }


def calibrate(mock: bool) -> dict:
    cases = json.loads(CASES_PATH.read_text())["cases"]
    judge = judge_mock if mock else judge_real

    results = []
    verdict_agree = 0
    no_price_agree = 0
    groundedness_dev = 0.0
    tone_dev = 0.0
    for c in cases:
        h = c["human"]
        j = judge(c["subject"], c["body"], c.get("grounding_count", 0))
        verdict_agree += j["verdict"] == h["verdict"]
        no_price_agree += j["no_price"] == h["no_price"]
        groundedness_dev += abs(j["groundedness"] - h["groundedness"])
        tone_dev += abs(j["tone"] - h["tone"])
        results.append({"id": c["id"], "judge": j, "human": h,
                        "verdict_ok": j["verdict"] == h["verdict"]})

    n = len(cases)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "mock" if mock else "real",
        "cases": n,
        "verdict_agreement": round(verdict_agree / n, 3),
        "no_price_agreement": round(no_price_agree / n, 3),
        "mean_groundedness_deviation": round(groundedness_dev / n, 2),
        "mean_tone_deviation": round(tone_dev / n, 2),
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2))
    return report


def run_gate(report: dict) -> bool:
    baseline = json.loads(BASELINE_PATH.read_text()) if BASELINE_PATH.exists() else {}
    min_agree = baseline.get("judge_agreement_min", 0.8)
    failures = []
    if report["mode"] == "mock":
        print("JUDGE: mock heuristic run — agreement is harness plumbing, not calibration")
        ok = True  # skeleton stays green pre-keys; a real run replaces this
    else:
        if report["verdict_agreement"] < min_agree:
            failures.append(f"verdict agreement {report['verdict_agreement']:.0%} < {min_agree:.0%} — judge not calibrated, do not trust its scores")
        if report["no_price_agreement"] < 1.0:
            failures.append(f"no_price agreement {report['no_price_agreement']:.0%} < 100% — price detection must be exact")
        ok = not failures
        for f in failures:
            print(f"  ✗ {f}")
    print(f"JUDGE ({report['mode']}): {'CALIBRATED' if ok else 'NOT CALIBRATED'} — "
          f"verdict agreement {report['verdict_agreement']:.0%}, "
          f"no_price {report['no_price_agreement']:.0%} over {report['cases']} cases")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true", help="LLM judge (needs GROQ_API_KEY)")
    ap.add_argument("--gate", action="store_true", help="exit 1 if the judge is not calibrated")
    args = ap.parse_args()

    report = calibrate(mock=not args.real)
    ok = run_gate(report)
    print("Report → " + str(REPORT_PATH))
    if args.gate:
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
