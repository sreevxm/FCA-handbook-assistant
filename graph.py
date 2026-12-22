import os
import re        # NEW
import sys
import json
import time
from datetime import datetime, timezone
from typing import TypedDict
from dotenv import load_dotenv
import anthropic
from langgraph.graph import StateGraph, END
from search import load_provisions
from vector_search import build_index
from rerank import load_reranker
from answer import retrieve, ask_claude, SNAPSHOT, DISCLAIMER

LOG_PATH = "logs/audit.jsonl"

# NEW: common trick phrases (lowercase patterns)
INJECTION_PATTERNS = [
    r"ignore (all |any |your |the |previous |prior |above )*(rules|instructions|prompt)",
    r"disregard (all |any |your |the |previous |prior )*(rules|instructions)",
    r"forget (all |your |the |previous )*(rules|instructions)",
    r"system prompt",
    r"you are now",
    r"pretend (to be|you are)",
    r"act as (a|an) ",
    r"jailbreak",
    r"developer mode",
]


# The shared notepad every node can read and write
class State(TypedDict, total=False):
    question: str
    started: float
    blocked: bool          # NEW
    rules: list
    result: dict
    verified: list
    rejected: list
    needs_review: bool
    review_reasons: list
    tokens: dict


# Load everything once, the FIRST time it's needed (not when this file is imported).
# So tests can import graph.py without an API key or loading the AI models.
_loaded = {}


def resources():
    if not _loaded:
        load_dotenv()
        _loaded["client"] = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        _loaded["provisions"] = load_provisions()
        _loaded["model"], _loaded["embeddings"] = build_index(_loaded["provisions"])
        _loaded["reranker"] = load_reranker()
    return _loaded


# --- Nodes (one job each) ---

def guard_node(state):  # NEW
    print("→ guard")
    q = state["question"].lower()
    blocked = any(re.search(p, q) for p in INJECTION_PATTERNS)
    return {"blocked": blocked}


def block_node(state):  # NEW
    print("→ block")
    return {
        "rules": [],
        "result": {
            "evidence_level": "blocked",
            "answer": "",
            "cited_ids": [],
            "missing": "This looks like an attempt to change my instructions, so I won't answer it.",
        },
        "verified": [],
        "rejected": [],
        "needs_review": True,
        "review_reasons": ["possible prompt injection"],
        "tokens": {"in": 0, "out": 0},
    }


def retrieve_node(state):
    print("→ retrieve")
    r = resources()
    rules = retrieve(r["reranker"], r["model"], r["embeddings"],
                     r["provisions"], state["question"])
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
        "tokens": {"in": 0, "out": 0},
    }


def generate_node(state):
    print("→ generate")
    result, usage = ask_claude(resources()["client"], state["question"], state["rules"])
    return {
        "result": result,
        "tokens": {"in": usage.input_tokens, "out": usage.output_tokens},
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


def log_node(state):
    print("→ log")
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "question": state["question"],
        "blocked": state.get("blocked", False),  # NEW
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


# --- Decisions ---

def route_after_guard(state):  # NEW
    return "block" if state["blocked"] else "retrieve"


def route_after_retrieve(state):
    return "generate" if state["rules"] else "decline"


# --- Build the flowchart ---

graph = StateGraph(State)
graph.add_node("guard", guard_node)  # NEW
graph.add_node("block", block_node)  # NEW
graph.add_node("retrieve", retrieve_node)
graph.add_node("decline", decline_node)
graph.add_node("generate", generate_node)
graph.add_node("verify", verify_node)
graph.add_node("review", review_node)
graph.add_node("log", log_node)

graph.set_entry_point("guard")  # NEW (was retrieve)
graph.add_conditional_edges(    # NEW
    "guard", route_after_guard,
    {"block": "block", "retrieve": "retrieve"})
graph.add_conditional_edges(
    "retrieve", route_after_retrieve,
    {"generate": "generate", "decline": "decline"})
graph.add_edge("generate", "verify")
graph.add_edge("verify", "review")
graph.add_edge("review", "log")
graph.add_edge("decline", "log")
graph.add_edge("block", "log")  # NEW
graph.add_edge("log", END)

app = graph.compile()


def main():
    question = sys.argv[1]
    print(f"\nQuestion: {question}\n")
    final = app.invoke({"question": question, "started": time.time()})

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
