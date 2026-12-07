import csv
from search import load_provisions, find_by_id, word_search
from vector_search import build_index, vector_search
from hybrid_search import hybrid_search
from bm25_search import build_bm25, bm25_search  # NEW


def is_correct(expected, found):
    if expected == "insufficient_evidence":
        return len(found) == 0
    allowed = expected.split("|")
    return any(e in found for e in allowed)


def main():
    provisions = load_provisions()
    model, embeddings = build_index(provisions)
    bm25 = build_bm25(provisions)  # NEW

    rows = []
    word_passed = 0
    vector_passed = 0
    hybrid_passed = 0
    bm25_passed = 0  # NEW

    print("WORD  VECTOR  HYBRID  BM25  QUESTION")  # NEW (added BM25)
    with open("evals/dev.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            expected = row["expected"]

            exact = find_by_id(provisions, question)
            if exact:
                word_found = [exact["id"]]
                vector_found = [exact["id"]]
                hybrid_found = [exact["id"]]
                bm25_found = [exact["id"]]  # NEW
            else:
                word_found = [p["id"]
                              for s, p in word_search(provisions, question)]
                vector_found = [p["id"] for s, p in vector_search(
                    model, embeddings, provisions, question)]
                hybrid_found = [p["id"] for c, w, v, p in hybrid_search(
                    model, embeddings, provisions, question)]
                bm25_found = [p["id"] for s, p in bm25_search(  # NEW
                    bm25, provisions, question, min_score=1.0)]

            word_ok = is_correct(expected, word_found)
            vector_ok = is_correct(expected, vector_found)
            hybrid_ok = is_correct(expected, hybrid_found)
            bm25_ok = is_correct(expected, bm25_found)  # NEW
            word_passed += word_ok
            vector_passed += vector_ok
            hybrid_passed += hybrid_ok
            bm25_passed += bm25_ok  # NEW

            w = "PASS" if word_ok else "FAIL"
            v = "PASS" if vector_ok else "FAIL"
            h = "PASS" if hybrid_ok else "FAIL"
            b = "PASS" if bm25_ok else "FAIL"  # NEW
            print(f"{w}  {v}    {h}    {b}  {question}")  # NEW (added b)

            rows.append({
                "question": question,
                "expected": expected,
                "word_found": ", ".join(word_found) or "nothing",
                "word_result": w,
                "vector_found": ", ".join(vector_found) or "nothing",
                "vector_result": v,
                "hybrid_found": ", ".join(hybrid_found) or "nothing",
                "hybrid_result": h,
                "bm25_found": ", ".join(bm25_found) or "nothing",  # NEW
                "bm25_result": b,  # NEW
            })

    with open("evals/results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWord search:   {word_passed} of {len(rows)}")
    print(f"Vector search: {vector_passed} of {len(rows)}")
    print(f"Hybrid search: {hybrid_passed} of {len(rows)}")
    print(f"BM25 search:   {bm25_passed} of {len(rows)}")  # NEW


if __name__ == "__main__":
    main()
