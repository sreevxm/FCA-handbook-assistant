import re
import sys
from rank_bm25 import BM25Okapi
from search import load_provisions, STOP_WORDS


def tokenize(text):
    words = re.findall(r"[a-z0-9]+(?:\.[a-z0-9]+)*", text.lower())
    return [w for w in words if w not in STOP_WORDS]


def build_bm25(provisions):
    corpus = [tokenize(p["id"] + " " + p["text"]) for p in provisions]
    return BM25Okapi(corpus)


def bm25_search(bm25, provisions, query, top_n=3, min_score=1.0):
    """Score rules by how often the question's words appear in them.
    Rare words count more than common ones.
    Return the top rules, ignoring any that score below the minimum."""
    scores = bm25.get_scores(tokenize(query))
    results = [(round(s, 2), p)
               for s, p in zip(scores, provisions) if s > min_score]
    results.sort(key=lambda r: r[0], reverse=True)
    return results[:top_n]


def main():
    query = sys.argv[1]
    provisions = load_provisions()
    bm25 = build_bm25(provisions)
    print(f"BM25 matches for: {query}\n")
    for score, p in bm25_search(bm25, provisions, query):
        print(f"{p['id']}  (BM25 {score})")


if __name__ == "__main__":
    main()
