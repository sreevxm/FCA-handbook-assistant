import sys
from search import load_provisions, word_search
from vector_search import build_index, vector_search
from bm25_search import bm25_search


def hybrid_search(model, embeddings, provisions, query,
                  top_n=3, word_weight=0.5, min_meaning=0.3):
    """Find rules using both word search and meaning search.
    Keep a rule if its meaning score is 0.3 or more, or all the words match.
    Then rank by mixing the two scores half and half."""

    everything = len(provisions)

    word_results = word_search(
        provisions, query, top_n=everything, min_match=0)
    vector_results = vector_search(model, embeddings, provisions, query,
                                   top_n=everything, min_score=-1)

    word_scores = {p["id"]: score for score, p in word_results}
    vector_scores = {p["id"]: score for score, p in vector_results}

    results = []
    for p in provisions:
        w = word_scores.get(p["id"], 0)
        v = vector_scores.get(p["id"], 0)
        strong_meaning = v >= min_meaning
        all_words_match = w == 1.0
        if strong_meaning or all_words_match:
            combined = word_weight * w + (1 - word_weight) * v
            results.append((round(combined, 2), round(w, 2), round(v, 2), p))

    results.sort(key=lambda r: r[0], reverse=True)
    return results[:top_n]


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 hybrid_search.py "your question"')
        return

    query = sys.argv[1]
    provisions = load_provisions()
    model, embeddings = build_index(provisions)

    print(f"Hybrid matches for: {query}\n")
    matches = hybrid_search(model, embeddings, provisions, query)
    if not matches:
        print("Nothing found. Not covered by PRIN 2A.5.")
    for combined, w, v, p in matches:
        print(f"{p['id']}  hybrid {combined}  (word {w}, meaning {v})")


def hybrid_v2(model, embeddings, bm25, provisions, query,
              top_n=3, min_meaning=0.3, min_bm25=1.0):
    everything = len(provisions)
    bm25_results = bm25_search(bm25, provisions, query,
                               top_n=everything, min_score=0)
    vector_results = vector_search(model, embeddings, provisions, query,
                                   top_n=everything, min_score=-1)
    bm25_scores = {p["id"]: s for s, p in bm25_results}
    vector_scores = {p["id"]: s for s, p in vector_results}

    results = []
    for p in provisions:
        b = bm25_scores.get(p["id"], 0)
        v = vector_scores.get(p["id"], 0)
        if v >= min_meaning or b >= min_bm25:
            b_norm = min(b / 5, 1.0)
            combined = 0.5 * b_norm + 0.5 * v
            results.append((round(combined, 2), round(b, 2), round(v, 2), p))
    results.sort(key=lambda r: r[0], reverse=True)
    return results[:top_n]


if __name__ == "__main__":
    main()
