import os
import sys
import json      # NEW
import time      # NEW
from datetime import datetime, timezone  # NEW
from typing import TypedDict
from dotenv import load_dotenv
import anthropic
from langgraph.graph import StateGraph, END
from search import load_provisions
from vector_search import build_index
from rerank import load_reranker
from answer import retrieve, ask_claude, SNAPSHOT, DISCLAIMER

LOG_PATH = "logs/audit.jsonl"  # NEW


# The shared notepad every node can read and write
class State(TypedDict, total=False):
    question: str
    started: float        # NEW
    rules: list
    result: dict
    verified: list
    rejected: list
    needs_review: bool
    review_reasons: list
    tokens: dict          # NEW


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
        "needs_review": False,
        "review_reasons": [],
        "tokens": {"in": 0, "out": 0},  # NEW
    }


def generate_node(state):
    print("→ generate")
    result, usage = ask_claude(client, state["question"], state["rules"])
    return {
        "result": result,
        "tokens": {"in": usage.input_tokens, "out": usage.output_tokens},  # NEW
    }


def verify_node(state):
    print("→ verify")
    retrieved = [p["id"] for p in state["rules"]]
    cited = state["result"].get("cited_ids", [])
    return {
        "verified": [i for i in cited if i in retrieved],
        "rejected": [i for i in cited if i not in retrieved],
    }


def review_node(state):
    print("→ review")
    level = state["result"].get("evidence_level")
    reasons = []
    if level == "partly_supported":
        reasons.append("the rules only partly answer this")
    if state.get("rejected"):
        reasons.append("a citation was removed")
    if level != "not_covered" and not state.get("verified"):
        reasons.append("no citation could be verified")
    if level == "not_covered":
        reasons.append(
            "rules were found but Claude said not covered, so search may have missed")
    return {"needs_review": bool(reasons), "review_reasons": reasons}


def log_node(state):  # NEW
    print("→ log")
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "question": state["question"],
        "retrieved": [p["id"] for p in state.get("rules", [])],
        "evidence_level": state["result"].get("evidence_level"),
        "answer": state["result"].get("answer", ""),
        "verified": state.get("verified", []),
        "rejected": state.get("rejected", []),
        "needs_review": state.get("needs_review", False),
        "review_reasons": state.get("review_reasons", []),
        "tokens": state.get("tokens", {}),
        "seconds": round(time.time() - state["started"], 2),
        "snapshot": SNAPSHOT,
    }
    os.makedirs("logs", exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return {}


# --- Decision: which way after retrieve? ---

def route_after_retrieve(state):
    return "generate" if state["rules"] else "decline"


# --- Build the flowchart ---

graph = StateGraph(State)
graph.add_node("retrieve", retrieve_node)
graph.add_node("decline", decline_node)
graph.add_node("generate", generate_node)
graph.add_node("verify", verify_node)
graph.add_node("review", review_node)
graph.add_node("log", log_node)  # NEW

graph.set_entry_point("retrieve")
graph.add_conditional_edges(
    "retrieve", route_after_retrieve,
    {"generate": "generate", "decline": "decline"})
graph.add_edge("generate", "verify")
graph.add_edge("verify", "review")
graph.add_edge("review", "log")   # NEW (was review → END)
graph.add_edge("decline", "log")  # NEW (was decline → END)
graph.add_edge("log", END)        # NEW

app = graph.compile()


def main():
    question = sys.argv[1]
    print(f"\nQuestion: {question}\n")
    final = app.invoke({"question": question, "started": time.time()})  # NEW

    r = final["result"]
    print(f"\nEvidence: {r['evidence_level'].replace('_', ' ').upper()}")
    if final.get("needs_review"):
        print(f"🚩 NEEDS HUMAN REVIEW: {'; '.join(final['review_reasons'])}")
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
