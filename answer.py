import os
import sys
import json
from typing import Literal
from pydantic import BaseModel, ValidationError
from dotenv import load_dotenv
import anthropic
from search import load_provisions, find_by_id
from vector_search import build_index
from rerank import load_reranker, rerank_search  # RR

MODEL = "claude-sonnet-5-5"
SNAPSHOT = "25 Sep 2026"
DISCLAIMER = "This is not legal advice."

SYSTEM_PROMPT = """You answer questions about the UK FCA Handbook, section PRIN 2A.5 (Consumer Duty).
Use ONLY the rules given to you. Never use outside knowledge.
Reply with JSON only, using these keys:
- "evidence_level": "fully_supported", "partly_supported" or "not_covered"
- "answer": 1 to 3 plain-English sentences (empty if not_covered)
- "cited_ids": list of the rule IDs you used, copied exactly
- "missing": what the rules do NOT say that the question asks (empty if nothing)"""


def retrieve(reranker, model, embeddings, provisions, question):  # RR
    exact = find_by_id(provisions, question)
    if exact:
        return [exact]
    return [p for s, p in rerank_search(  # RR
        reranker, model, embeddings, provisions, question)]


def build_prompt(question, rules):
    rule_text = "\n\n".join(
        f"[{p['id']}] ({p['type']}, last changed {p['provision_date']})\n{p['text']}"
        for p in rules
    )
    return f"RULES:\n{rule_text}\n\nQUESTION: {question}"


class ClaudeAnswer(BaseModel):
    evidence_level: Literal["fully_supported",
                            "partly_supported", "not_covered"]
    answer: str = ""
    cited_ids: list[str] = []
    missing: str | list[str] = ""


SAFE_FALLBACK = {
    "evidence_level": "not_covered",
    "answer": "",
    "cited_ids": [],
    "missing": "Could not read the AI's reply.",
}


def ask_claude(client, question, rules, tries=2):
    for attempt in range(tries):
        message = client.messages.create(
            model=MODEL,
            max_tokens=500,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": build_prompt(question, rules)}],
        )
        text = next((b.text for b in message.content if b.type == "text"), "")
        json_text = text[text.find("{"): text.rfind("}") + 1]
        try:
            checked = ClaudeAnswer.model_validate_json(json_text)
            return checked.model_dump(), message.usage
        except ValidationError:
            continue
    return SAFE_FALLBACK, message.usage


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 answer.py "your question"')
        return

    question = sys.argv[1]
    load_dotenv()
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    provisions = load_provisions()
    model, embeddings = build_index(provisions)
    reranker = load_reranker()  # RR

    rules = retrieve(reranker, model, embeddings, provisions, question)  # RR

    print(f"\nQuestion: {question}\n")

    if not rules:
        print("Evidence: NOT COVERED")
        print("PRIN 2A.5 doesn't answer this, so I won't guess.")
        print(f"\nHandbook as at {SNAPSHOT} · {DISCLAIMER}")
        return

    result, usage = ask_claude(client, question, rules)

    retrieved_ids = [p["id"] for p in rules]
    cited = result.get("cited_ids", [])
    verified = [i for i in cited if i in retrieved_ids]
    rejected = [i for i in cited if i not in retrieved_ids]

    print(f"Evidence: {result['evidence_level'].replace('_', ' ').upper()}")
    if result.get("answer"):
        print(f"\n{result['answer']}")
    if result.get("missing"):
        print(f"\nNot covered: {result['missing']}")

    print("\nSources:")
    for p in rules:
        if p["id"] in verified:
            print(f"  ✓ {p['id']}  {p['source_url']}")
    if rejected:
        print(
            f"  ⚠ Removed citations not in the retrieved rules: {', '.join(rejected)}")

    print(f"\nHandbook as at {SNAPSHOT} · {DISCLAIMER}")
    print(f"(tokens: {usage.input_tokens} in, {usage.output_tokens} out)")


if __name__ == "__main__":
    main()
