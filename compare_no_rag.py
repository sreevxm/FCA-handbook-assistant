"""Experiment: do we even need search? Give Claude ALL 15 rules instead."""
import os
import csv
import time
from dotenv import load_dotenv
import anthropic
from search import load_provisions
from answer import ask_claude

DATASETS = {"dev": "evals/dev.csv", "heldout": "evals/heldout.csv"}


def main():
    load_dotenv()
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    provisions = load_provisions()
    all_ids = [p["id"] for p in provisions]

    right = total = refuse_right = refuse_total = 0
    tokens, seconds = [], []

    for name, path in DATASETS.items():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                question, expected = row["question"], row["expected"]
                start = time.time()
                result, usage = ask_claude(client, question, provisions)
                seconds.append(time.time() - start)
                tokens.append(usage.input_tokens + usage.output_tokens)

                level = result["evidence_level"]
                cited = [i for i in result["cited_ids"] if i in all_ids]
                if expected == "insufficient_evidence":
                    refuse_total += 1
                    ok = level == "not_covered"
                    refuse_right += ok
                else:
                    total += 1
                    ok = any(e in cited for e in expected.split("|"))
                    right += ok
                print("✓" if ok else "✗", f"({name})", question)

    print("\nALL 15 RULES IN THE PROMPT (no search)")
    print(f"Accuracy:  {right}/{total}")
    print(f"Refusals:  {refuse_right}/{refuse_total}")
    print(f"Avg tokens: {round(sum(tokens) / len(tokens))}")
    print(f"Avg seconds: {round(sum(seconds) / len(seconds), 2)}")
    print("\nYour Report Card (with search): accuracy 20/22, refusals 8/8, ~970 tokens, ~2 s")


if __name__ == "__main__":
    main()
