"""Ask every test question through the running API and write results.csv.
Usage: start the server (python -m app), then in another terminal: python scripts/evaluate.py"""
import csv
import json
import time
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:8000"
PAUSE_SECONDS = 6   # gap between questions, to stay under the free-tier rate limit


def judge(response: dict, expected: dict) -> tuple[str, str]:
    answered = response.get("answered")
    if expected["type"] == "refuse":
        if answered:
            return "missed_refusal", "answered although the policies do not cover this"
        return "correct_refusal", ""
    if not answered:
        return "wrong_refusal", "refused but the answer is in " + ", ".join(expected["docs"])

    answer = response.get("answer", "").lower().replace(",", "")
    missing_facts = []
    for item in expected["must_include"]:
        options = item if isinstance(item, list) else [item]
        if not any(o.lower().replace(",", "") in answer for o in options):
            missing_facts.append(options[0])
    cited = {c["doc_id"] for c in response.get("citations", [])}
    missing_docs = [d for d in expected["docs"] if d not in cited]

    if not missing_facts and not missing_docs:
        return "correct", ""
    notes = []
    if missing_facts:
        notes.append("answer is missing: " + "; ".join(missing_facts))
    if missing_docs:
        notes.append("did not cite: " + ", ".join(missing_docs))
    total = len(expected["must_include"]) + len(expected["docs"])
    outcome = "incorrect" if len(missing_facts) + len(missing_docs) == total else "partially_correct"
    return outcome, "; ".join(notes)


def main():
    expected = json.loads((ROOT / "scripts" / "expected.json").read_text())
    with open(ROOT / "data" / "test_questions.csv", newline="", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))

    httpx.get(f"{URL}/health", timeout=10).raise_for_status()   # fail fast if the server isn't running
    rows, counts = [], Counter()
    for i, q in enumerate(questions):
        if i > 0:
            time.sleep(PAUSE_SECONDS)
        r = httpx.post(f"{URL}/ask", json={"question": q["question"]}, timeout=70)
        if r.status_code == 200:
            response = r.json()
            outcome, notes = judge(response, expected[q["id"]])
        else:
            response = {"answered": False, "answer": f"HTTP {r.status_code}: {r.text}", "citations": []}
            outcome, notes = "incorrect", f"request failed with HTTP {r.status_code}"
        counts[outcome] += 1
        rows.append({
            "id": q["id"],
            "question": q["question"],
            "answered": str(bool(response.get("answered"))).lower(),
            "answer": response.get("answer", ""),
            "citations": ";".join(dict.fromkeys(f"{c['doc_id']}#{c['section']}" for c in response.get("citations", []))),            "outcome": outcome,
            "notes": notes,
        })
        print(f"[{q['id']:>2}] {outcome:<17} {response.get('answer', '')[:80]}")

    with open(ROOT / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "question", "answered", "answer", "citations", "outcome", "notes"])
        writer.writeheader()
        writer.writerows(rows)

    failures = sum(n for k, n in counts.items() if k not in ("correct", "correct_refusal"))
    print(f"\nCorrect answers: {counts['correct']}   Correct refusals: {counts['correct_refusal']}   Failures: {failures}")


if __name__ == "__main__":
    main()