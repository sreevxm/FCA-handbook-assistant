import csv
from search import load_provisions, find_by_id, word_search


def run_search(provisions, question):
    exact = find_by_id(provisions, question)
    if exact:
        return [exact["id"]]
    return [p["id"] for score, p in word_search(provisions, question)]


def main():
    provisions = load_provisions()
    rows = []
    passed = 0

    with open("evals/dev.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            expected = row["expected"]
            found = run_search(provisions, question)

            if expected == "insufficient_evidence":
                ok = len(found) == 0
            else:
                ok = expected in found

            passed += ok
            result = "PASS" if ok else "FAIL"
            found_text = ", ".join(found) or "nothing"
            print(f"{result}  {question}  ->  {found_text}")
            rows.append({"question": question, "expected": expected,
                         "found": found_text, "result": result})

    with open("evals/results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["question", "expected", "found", "result"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nPassed {passed} of {len(rows)}")


if __name__ == "__main__":
    main()
