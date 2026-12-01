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


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 search.py "PRIN 2A.5.3R"')
        return

    query = sys.argv[1]
    provisions = load_provisions()
    result = find_by_id(provisions, query)

    if result is None:
        print(f"No provision found with ID: {query}")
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
