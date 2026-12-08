import re
import json
import sys


def load_provisions(path="data/provisions.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# NEW: finds a rule ID anywhere in the question, e.g. "Explain PRIN 2A.5.12G."
ID_PATTERN = re.compile(r"(?:PRIN\s*)?(2A\.5\.\d+[RG])", re.IGNORECASE)


def find_by_id(provisions, query):  # NEW
    match = ID_PATTERN.search(query)
    if not match:
        return None
    wanted = "PRIN " + match.group(1).upper()
    for p in provisions:
        if p["id"].upper() == wanted:
            return p
    return None


STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "be", "do", "does", "this", "that", "what", "how", "many",
    "should", "can", "me", "show", "them", "it", "by", "at", "from",
    "firm", "firms", "must",
}


def word_search(provisions, query, top_n=3, min_match=0.5):
    words = [w.strip("?.,!") for w in query.lower().split()]
    words = [w for w in words if w and w not in STOP_WORDS]
    if not words:
        return []

    results = []
    for p in provisions:
        text = (p["id"] + " " + p["text"]).lower()
        matched = sum(1 for w in words if w in text)
        coverage = matched / len(words)
        if coverage >= min_match:
            results.append((round(coverage, 2), p))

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
