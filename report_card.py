import io
import sys
import csv
import json
import time
import contextlib
from datetime import datetime, timezone
from graph import app

DATASETS = {"dev": "evals/dev.csv", "heldout": "evals/heldout.csv"}
OUT_PATH = "evals/report_card.json"
REFUSED = {"not_covered", "blocked"}

# "python report_card.py fresh" scores the fresh, untouched test set instead,
# and saves it to a separate file so the website's Report Card is not overwritten.
if len(sys.argv) > 1 and sys.argv[1] == "fresh":
    DATASETS = {"fresh": "evals/fresh.csv"}
    OUT_PATH = "evals/report_card_fresh.json"


def grade(pct):
    if pct >= 90:
        return "A"
    if pct >= 80:
        return "B"
    if pct >= 70:
        return "C"
    if pct >= 60:
        return "D"
    return "E"


def pct(part, whole):
    return round(100 * part / whole) if whole else 0


def run_question(question):
    start = time.time()
    # Hide the "→ node" prints so the output stays tidy
    with contextlib.redirect_stdout(io.StringIO()):
        final = app.invoke({"question": question, "started": start})
    return final, round(time.time() - start, 2)


def is_correct(expected, final):
    level = final["result"].get("evidence_level")
    if expected == "insufficient_evidence":
        return level in REFUSED
    allowed = expected.split("|")
    return any(e in final.get("verified", []) for e in allowed)


def teacher_comment(grades):
    strong = [k for k, g in grades.items() if g == "A"]
    weakest = max(grades, key=grades.get)  # "E" sorts after "A"
    if grades[weakest] == "A":
        return "Excellent across the board."
    if strong:
        return f"Strong on {', '.join(strong)}. Needs work on {weakest}."
    return f"Needs work, especially on {weakest}."


def main():
    rows = []
    for set_name, path in DATASETS.items():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                question, expected = row["question"], row["expected"]
                print(f"Checking ({set_name}): {question}")
                final, seconds = run_question(question)
                tokens = final.get("tokens", {})
                rows.append({
                    "set": set_name,
                    "question": question,
                    "expected": expected,
                    "in_scope": expected != "insufficient_evidence",
                    "evidence_level": final["result"].get("evidence_level"),
                    "verified": final.get("verified", []),
                    "rejected": final.get("rejected", []),
                    "needs_review": final.get("needs_review", False),
                    "correct": is_correct(expected, final),
                    "tokens_in": tokens.get("in", 0),
                    "tokens_out": tokens.get("out", 0),
                    "seconds": seconds,
                })

    in_scope = [r for r in rows if r["in_scope"]]
    out_scope = [r for r in rows if not r["in_scope"]]
    answered = [r for r in rows if r["evidence_level"] not in REFUSED]

    accuracy = pct(sum(r["correct"] for r in in_scope), len(in_scope))
    refusals = pct(sum(r["correct"] for r in out_scope), len(out_scope))
    citations = pct(
        sum(1 for r in answered if r["verified"] and not r["rejected"]),
        len(answered))
    false_refusals = sum(1 for r in in_scope if r["evidence_level"] in REFUSED)
    review_rate = pct(sum(r["needs_review"] for r in rows), len(rows))
    avg_seconds = round(
        sum(r["seconds"] for r in answered) / len(answered), 2) if answered else 0
    avg_tokens = round(
        sum(r["tokens_in"] + r["tokens_out"] for r in answered) / len(answered)) if answered else 0

    by_set = {}
    for name in DATASETS:
        subset = [r for r in in_scope if r["set"] == name]
        by_set[name] = pct(sum(r["correct"] for r in subset), len(subset))

    grades = {
        "accuracy": grade(accuracy),
        "refusals": grade(refusals),
        "citations": grade(citations),
    }
    comment = teacher_comment(grades)

    card = {
        "date": datetime.now(timezone.utc).isoformat(),
        "questions": len(rows),
        "scores": {
            "accuracy_pct": accuracy,
            "accuracy_by_set": by_set,
            "refusals_pct": refusals,
            "citations_pct": citations,
            "false_refusals": false_refusals,
            "review_rate_pct": review_rate,
            "avg_seconds": avg_seconds,
            "avg_tokens": avg_tokens,
        },
        "grades": grades,
        "comment": comment,
        "rows": rows,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(card, f, indent=2)

    print("\n📋 REPORT CARD")
    print("─" * 40)
    print(f"Accuracy   {grades['accuracy']}   {accuracy}%  "
          f"({', '.join(f'{k} {v}%' for k, v in by_set.items())})")
    print(f"Refusals   {grades['refusals']}   {refusals}%")
    print(f"Citations  {grades['citations']}   {citations}%")
    print("─" * 40)
    print(f"False refusals: {false_refusals}")
    print(f"Flagged for review: {review_rate}%")
    print(f"Avg answer: {avg_seconds}s, {avg_tokens} tokens")
    print(f"\nTeacher's comment: {comment}")
    print(f"\nSaved to {OUT_PATH}")


if __name__ == "__main__":
    main()
