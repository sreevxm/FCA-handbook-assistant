import csv
from search import load_provisions, find_by_id, word_search
from vector_search import build_index, vector_search
from hybrid_search import hybrid_search, hybrid_v2  # V2
from bm25_search import build_bm25, bm25_search


def is_correct(expected, found):
    if expected == "insufficient_evidence":
        return len(found) == 0
    allowed = expected.split("|")
    return any(e in found for e in allowed)


def main():
    provisions = load_provisions()
    model, embeddings = build_index(provisions)
    bm25 = build_bm25(provisions)

    rows = []
    word_passed = 0
    vector_passed = 0
    hybrid_passed = 0
    bm25_passed = 0
    v2_passed = 0  # V2

    print("WORD  VECTOR  HYBRID  BM25  V2    QUESTION")  # V2
    with open("evals/dev.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            expected = row["expected"]

            exact = find_by_id(provisions, question)
            if exact:
                word_found = [exact["id"]]
                vector_found = [exact["id"]]
                hybrid_found = [exact["id"]]
                bm25_found = [exact["id"]]
                v2_found = [exact["id"]]  # V2
            else:
                word_found = [p["id"]
                              for s, p in word_search(provisions, question)]
                vector_found = [p["id"] for s, p in vector_search(
                    model, embeddings, provisions, question)]
                hybrid_found = [p["id"] for c, w, v, p in hybrid_search(
                    model, embeddings, provisions, question)]
                bm25_found = [p["id"] for s, p in bm25_search(
                    bm25, provisions, question, min_score=1.0)]
                v2_found = [p["id"] for c, b, v, p in hybrid_v2(  # V2
                    model, embeddings, bm25, provisions, question)]

            word_ok = is_correct(expected, word_found)
            vector_ok = is_correct(expected, vector_found)
            hybrid_ok = is_correct(expected, hybrid_found)
            bm25_ok = is_correct(expected, bm25_found)
            v2_ok = is_correct(expected, v2_found)  # V2
            word_passed += word_ok
            vector_passed += vector_ok
            hybrid_passed += hybrid_ok
            bm25_passed += bm25_ok
            v2_passed += v2_ok  # V2

            w = "PASS" if word_ok else "FAIL"
            v = "PASS" if vector_ok else "FAIL"
            h = "PASS" if hybrid_ok else "FAIL"
            b = "PASS" if bm25_ok else "FAIL"
            x = "PASS" if v2_ok else "FAIL"  # V2
            print(f"{w}  {v}    {h}    {b}  {x}  {question}")  # V2

            rows.append({
                "question": question,
                "expected": expected,
                "word_found": ", ".join(word_found) or "nothing",
                "word_result": w,
                "vector_found": ", ".join(vector_found) or "nothing",
                "vector_result": v,
                "hybrid_found": ", ".join(hybrid_found) or "nothing",
                "hybrid_result": h,
                "bm25_found": ", ".join(bm25_found) or "nothing",
                "bm25_result": b,
                "v2_found": ", ".join(v2_found) or "nothing",  # V2
                "v2_result": x,  # V2
            })

    with open("evals/results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWord search:   {word_passed} of {len(rows)}")
    print(f"Vector search: {vector_passed} of {len(rows)}")
    print(f"Hybrid search: {hybrid_passed} of {len(rows)}")
    print(f"BM25 search:   {bm25_passed} of {len(rows)}")
    print(f"Hybrid v2:     {v2_passed} of {len(rows)}")  # V2


if __name__ == "__main__":
    main()
