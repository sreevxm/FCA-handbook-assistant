import sys
from sentence_transformers import CrossEncoder
from search import load_provisions
from vector_search import build_index
from hybrid_search import hybrid_search

RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


def load_reranker():
    return CrossEncoder(RERANK_MODEL)


def rerank_search(reranker, model, embeddings, provisions, query,
                  top_n=3, pool=8):
    """Get 8 candidate rules from hybrid search,
    then let a cross-encoder read each question and rule together and score them.
    Keep the top 3 best matches."""
    candidates = hybrid_search(
        model, embeddings, provisions, query, top_n=pool)
    if not candidates:
        return []
    rules = [c[3] for c in candidates]
    pairs = [(query, p["id"] + " " + p["text"]) for p in rules]
    scores = reranker.predict(pairs)
    ranked = sorted(zip(scores, rules), key=lambda r: r[0], reverse=True)
    return [(round(float(s), 2), p) for s, p in ranked[:top_n]]


def main():
    query = sys.argv[1]
    provisions = load_provisions()
    model, embeddings = build_index(provisions)
    reranker = load_reranker()
    print(f"Reranked matches for: {query}\n")
    for score, p in rerank_search(reranker, model, embeddings, provisions, query):
        print(f"{p['id']}  (rerank {score})")


if __name__ == "__main__":
    main()
