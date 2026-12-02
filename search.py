import json
import sys


def load_provisions(path="data/provisions.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_by_id(provisions, query):
    query = query.strip().upper()
    for p in provisions:
        if p["id"].upper() == query:
            return p
    return None


def word_search(provisions, query, top_n=3):
    words = query.lower().replace(",", " ").split()
    results = []
    for p in provisions:
        text = p["text"].lower()
        score = sum(text.count(w) for w in words)
        if score > 0:
            results.append((score, p))
    results.sort(key=lambda r: r[0], reverse=True)
    return results[:top_n]


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 search.py "PRIN 2A.5.3R"')
        return

    query = sys.argv[1]
    provisions = load_provisions()
    result = find_by_id(provisions, query)

    if result is None:
        matches = word_search(provisions, query)
        if not matches:
            print(f"No provisions found for: {query}")
            return
        print(f"Top matches for: {query}\n")
        for score, p in matches:
            print(f"{p['id']}  (score {score})")
            print(p["text"][:150] + "...")
            print("Source:", p["source_url"])
            print()
        return

    print(result["id"], f"({result['type']})")
    print("Provision date:", result["provision_date"])
    print("Handbook as at:", result["snapshot_date"])
    print()
    print(result["text"])
    print()
    print("Source:", result["source_url"])
    print("This is not legal advice.")


if __name__ == "__main__":
    main()
