import sys
from sentence_transformers import SentenceTransformer, util
from search import load_provisions

MODEL_NAME = "all-MiniLM-L6-v2"


def build_index(provisions):
    model = SentenceTransformer(MODEL_NAME)
    texts = [p["id"] + " " + p["text"] for p in provisions]
    embeddings = model.encode(texts, convert_to_tensor=True)
    return model, embeddings


def vector_search(model, embeddings, provisions, query, top_n=3, min_score=0.3):
    query_embedding = model.encode(query, convert_to_tensor=True)
    scores = util.cos_sim(query_embedding, embeddings)[0].tolist()

    results = []
    for score, p in zip(scores, provisions):
        if score >= min_score:
            results.append((round(score, 2), p))

    results.sort(key=lambda r: r[0], reverse=True)
    return results[:top_n]


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 vector_search.py "phone calls with customers"')
        return

    query = sys.argv[1]
    provisions = load_provisions()
    model, embeddings = build_index(provisions)

    print(f"Top matches by meaning for: {query}\n")
    for score, p in vector_search(model, embeddings, provisions, query):
        print(f"{p['id']}  (similarity {score})")
        print(p["text"][:120] + "...")
        print()


if __name__ == "__main__":
    main()
