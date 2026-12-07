import sys
import csv
from search import load_provisions, find_by_id, word_search
from vector_search import build_index, vector_search
from hybrid_search import hybrid_search, hybrid_v2
from bm25_search import build_bm25, bm25_search
from rerank import load_reranker, rerank_search


def is_correct(expected, found):
    if expected == "insufficient_evidence":
        return len(found) == 0
    allowed = expected.split("|")
    return any(e in found for e in allowed)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "evals/dev.csv"
    out_path = path.replace(".csv", "_results.csv")

    provisions = load_provisions()
    model, embeddings = build_index(provisions)
    bm25 = build_bm25(provisions)
    reranker = load_reranker()

    rows = []
    word_passed = 0
    vector_passed = 0
    hybrid_passed = 0
    bm25_passed = 0
    v2_passed = 0
    rr_passed = 0
    hybrid_top1 = 0
    rr_top1 = 0

    print("WORD  VECTOR  HYBRID  BM25  V2    RERANK  QUESTION")
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = row["question"]
            expected = row["expected"]

            exact = find_by_id(provisions, question)
            if exact:
                word_found = [exact["id"]]
                vector_found = [exact["id"]]
                hybrid_found = [exact["id"]]
                bm25_found = [exact["id"]]
                v2_found = [exact["id"]]
                rr_found = [exact["id"]]
            else:
                word_found = [p["id"]
                              for s, p in word_search(provisions, question)]
                vector_found = [p["id"] for s, p in vector_search(
                    model, embeddings, provisions, question)]
                hybrid_found = [p["id"] for c, w, v, p in hybrid_search(
                    model, embeddings, provisions, question)]
                bm25_found = [p["id"] for s, p in bm25_search(
                    bm25, provisions, question, min_score=1.0)]
                v2_found = [p["id"] for c, b, v, p in hybrid_v2(
                    model, embeddings, bm25, provisions, question)]
                rr_found = [p["id"] for s, p in rerank_search(
                    reranker, model, embeddings, provisions, question)]

            word_ok = is_correct(expected, word_found)
            vector_ok = is_correct(expected, vector_found)
            hybrid_ok = is_correct(expected, hybrid_found)
            bm25_ok = is_correct(expected, bm25_found)
            v2_ok = is_correct(expected, v2_found)
            rr_ok = is_correct(expected, rr_found)
            hybrid_top1 += is_correct(expected, hybrid_found[:1])
            rr_top1 += is_correct(expected, rr_found[:1])
            word_passed += word_ok
            vector_passed += vector_ok
            hybrid_passed += hybrid_ok
            bm25_passed += bm25_ok
            v2_passed += v2_ok
            rr_passed += rr_ok

            w = "PASS" if word_ok else "FAIL"
            v = "PASS" if vector_ok else "FAIL"
            h = "PASS" if hybrid_ok else "FAIL"
            b = "PASS" if bm25_ok else "FAIL"
            x = "PASS" if v2_ok else "FAIL"
            r = "PASS" if rr_ok else "FAIL"
            print(f"{w}  {v}    {h}    {b}  {x}  {r}    {question}")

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
                "v2_found": ", ".join(v2_found) or "nothing",
                "v2_result": x,
                "rerank_found": ", ".join(rr_found) or "nothing",
                "rerank_result": r,
            })

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWord search:   {word_passed} of {len(rows)}")
    print(f"Vector search: {vector_passed} of {len(rows)}")
    print(f"Hybrid search: {hybrid_passed} of {len(rows)}")
    print(f"BM25 search:   {bm25_passed} of {len(rows)}")
    print(f"Hybrid v2:     {v2_passed} of {len(rows)}")
    print(f"Rerank:        {rr_passed} of {len(rows)}")
    print(f"\nTop-1 hybrid:  {hybrid_top1} of {len(rows)}")
    print(f"Top-1 rerank:  {rr_top1} of {len(rows)}")
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
