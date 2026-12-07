import os
import sys
from typing import TypedDict
from dotenv import load_dotenv
import anthropic
from langgraph.graph import StateGraph, END
from search import load_provisions
from vector_search import build_index
from rerank import load_reranker
from answer import retrieve, ask_claude, SNAPSHOT, DISCLAIMER


# The shared notepad every node can read and write
class State(TypedDict, total=False):
    question: str
    rules: list
    result: dict
    verified: list
    rejected: list


# Load everything once
load_dotenv()
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
provisions = load_provisions()
model, embeddings = build_index(provisions)
reranker = load_reranker()


# --- Nodes (one job each) ---

def retrieve_node(state):
    print("→ retrieve")
    rules = retrieve(reranker, model, embeddings,
                     provisions, state["question"])
    return {"rules": rules}


def decline_node(state):
    print("→ decline")
    return {
        "result": {
            "evidence_level": "not_covered",
            "answer": "",
            "cited_ids": [],
            "missing": "PRIN 2A.5 doesn't answer this, so I won't guess.",
        },
        "verified": [],
        "rejected": [],
    }


def generate_node(state):
    print("→ generate")
    result, usage = ask_claude(client, state["question"], state["rules"])
    return {"result": result}


def verify_node(state):
    print("→ verify")
    retrieved = [p["id"] for p in state["rules"]]
    cited = state["result"].get("cited_ids", [])
    return {
        "verified": [i for i in cited if i in retrieved],
        "rejected": [i for i in cited if i not in retrieved],
    }


# --- Decision: which way after retrieve? ---

def route_after_retrieve(state):
    return "generate" if state["rules"] else "decline"


# --- Build the flowchart ---

graph = StateGraph(State)
graph.add_node("retrieve", retrieve_node)
graph.add_node("decline", decline_node)
graph.add_node("generate", generate_node)
graph.add_node("verify", verify_node)

graph.set_entry_point("retrieve")
graph.add_conditional_edges(
    "retrieve", route_after_retrieve,
    {"generate": "generate", "decline": "decline"})
graph.add_edge("generate", "verify")
graph.add_edge("verify", END)
graph.add_edge("decline", END)

app = graph.compile()


def main():
    question = sys.argv[1]
    print(f"\nQuestion: {question}\n")
    final = app.invoke({"question": question})

    r = final["result"]
    print(f"\nEvidence: {r['evidence_level'].replace('_', ' ').upper()}")
    if r.get("answer"):
        print(f"\n{r['answer']}")
    if r.get("missing"):
        print(f"\nNot covered: {r['missing']}")
    if final.get("verified"):
        print("\nSources:")
        for p in final["rules"]:
            if p["id"] in final["verified"]:
                print(f"  ✓ {p['id']}  {p['source_url']}")
    if final.get("rejected"):
        print(f"  ⚠ Removed citations: {', '.join(final['rejected'])}")
    print(f"\nHandbook as at {SNAPSHOT} · {DISCLAIMER}")


if __name__ == "__main__":
    main()
