import csv
from search import load_provisions, find_by_id, word_search
from vector_search import build_index, vector_search


def is_correct(expected, found):
    if expected == "insufficient_evidence":
        return len(found) == 0
    allowed = expected.split("|")
    return any(e in found for e in allowed)


def main():
    provisions = load_provisions()
    model, embeddings = build_index(provisions)

    rows = []
    word_passed = 0
    vector_passed = 0

    print("WORD  VECTOR  QUESTION")
    with open("evals/dev.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            expected = row["expected"]

            exact = find_by_id(provisions, question)
            if exact:
                word_found = [exact["id"]]
                vector_found = [exact["id"]]
            else:
                word_found = [p["id"]
                              for s, p in word_search(provisions, question)]
                vector_found = [p["id"] for s, p in vector_search(
                    model, embeddings, provisions, question)]

            word_ok = is_correct(expected, word_found)
            vector_ok = is_correct(expected, vector_found)
            word_passed += word_ok
            vector_passed += vector_ok

            w = "PASS" if word_ok else "FAIL"
            v = "PASS" if vector_ok else "FAIL"
            print(f"{w}  {v}    {question}")

            rows.append({
                "question": question,
                "expected": expected,
                "word_found": ", ".join(word_found) or "nothing",
                "word_result": w,
                "vector_found": ", ".join(vector_found) or "nothing",
                "vector_result": v,
            })

    with open("evals/results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWord search:   {word_passed} of {len(rows)}")
    print(f"Vector search: {vector_passed} of {len(rows)}")


if __name__ == "__main__":
    main()
