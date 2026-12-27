# FCA Notebook: Consumer Duty assistant

**[Read the UX case study →](https://sreevxm.github.io/FCA-handbook-assistant/case-study/)**
![tests](https://github.com/sreevxm/FCA-handbook-assistant/actions/workflows/tests.yml/badge.svg)

Ask a question about the FCA's Consumer Duty rules and get a plain-English answer, **with the exact rule it's based on**. If the rules don't cover the question, it says so instead of guessing.

> **Scope:** PRIN 2A.5 (Consumer understanding), FCA Handbook as at 25 Sep 2026.
> **This is not legal advice.**

![Ask page](docs/ask.png)

## What it does

- **Answers from the rules only.** Every answer cites the rule ID, its date and a link to the FCA Handbook.
- **Checks its own citations.** Any rule the AI cites that wasn't retrieved is removed.
- **Says "not covered"** when the rules don't answer the question, and never calls the AI if nothing relevant is found (no guessing, no cost).
- **Validates the AI's reply.** Claude's JSON is checked with Pydantic; a bad reply is retried once, then safely falls back to "not covered" and is flagged.
- **Flags answers for human review** when they're only partly supported or something looks off.
- **Blocks common prompt-injection attempts** like "ignore your rules…".
- **Logs every answer** (evidence, citations, review flag, tokens, speed) for auditing.

## How it works

```
question
  → guard        block prompt-injection attempts
  → retrieve     exact rule ID, or hybrid search (keywords + meaning) + cross-encoder rerank
  → decline      if nothing relevant: "not covered", no AI call
  → generate     Claude answers using ONLY the retrieved rules (JSON: answer, cited IDs, evidence level)
  → verify       keep only citations that were actually retrieved
  → review       flag partly supported / unverified / suspicious answers
  → log          audit record
```

Built with **Python, LangGraph, sentence-transformers, FastAPI, Pydantic** and the **Claude API**.

## Results

![Report Card showing 82% accuracy on 50 fresh questions](docs/report-card.png)

**Fresh test set** (`evals/fresh.csv`): 50 new questions, written and committed *before* running, then scored once with `python3 report_card.py fresh` and not tuned afterwards.

| Area | Grade | Score |
|---|---|---|
| Accuracy | B | 82% (31 of 38) |
| Refusals (out-of-scope questions) | A | 100% (12 of 12) |
| Citations verified | A | 100% |

- False refusals: 4 · Flagged for review: 28% · Avg answer: 1.9s, ~960 tokens
- 7 misses: 4 ended as "not covered" (in 1, search found nothing; in 3, search returned other rules and Claude said they didn't answer the question), and 3 cited a nearby rule but were flagged "partly supported" for review. No made-up citations, and no answers to out-of-scope questions. Full write-up: [FAILURES.md](FAILURES.md).

**Original test sets**: 30 questions (10 dev, 20 held-out) run through the full app. An answer only counts as correct if it cites a correct rule with a verified citation.

| Area | Grade | Score |
|---|---|---|
| Accuracy | A | 91% (dev 86%, held-out 93%) |
| Refusals (out-of-scope questions) | A | 100% |
| Citations verified | A | 100% |

- False refusals: 2 · Flagged for review: 20% · Avg answer: 2.0s, ~970 tokens · Declines: 0 tokens

**Search experiments** (10 dev questions, then 20 held-out questions run once):

| Method | Dev | Held-out |
|---|---|---|
| Word search | 7/10 | 13/20 |
| Vector search | 5/10 | 16/20 |
| BM25 | 6/10 | 11/20 |
| Hybrid (word + vector) | 8/10 | 16/20 |
| **Hybrid + rerank (used)** | **8/10** | **18/20** |

**Do we even need search?** With only 15 rules, I tested giving Claude *all* of them instead of searching (`compare_no_rag.py`, same 30 questions):

| | With search (the app) | All 15 rules, no search |
|---|---|---|
| Accuracy | 20/22 | 22/22 |
| Refusals | 8/8 | 8/8 |
| Tokens per question | ~970 | ~3,180 (3.3×) |
| Avg time | ~2.0s | ~1.7s |

At this size, putting every rule in the prompt is more accurate. Search misses some wording gaps but uses 3.3× fewer tokens. Search matters when the corpus grows: the full FCA Handbook has thousands of provisions that won't fit in one prompt.

This experiment also exposed a real bug: Claude sometimes returns a thinking block before the answer, and the code read only the first block. It now picks the text block by type, with a test to prove it.

**Honest limits**
- The test sets are small (30 + 50 questions) and written by me with AI help. The held-out set was run once, then one bug was fixed after seeing it, which is why the fresh set exists: it gives the honest number (82%).
- Accuracy checks the cited rule, not whether every sentence of the answer is faithful to it.
- Known gaps: wording gaps ("social media", "pressure selling" don't match the rules' wording) and two-part questions, which are caught by the review flag rather than fixed in search.

**What went wrong and how it was fixed:** four real failures, each with its cause and regression test, are written up in [FAILURES.md](FAILURES.md).

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
echo "ANTHROPIC_API_KEY=your-key-here" > .env
uvicorn api:api --reload
```

Then open http://127.0.0.1:8000

## Tests

```bash
python3 -m pytest                          # code tests (no API calls)
python3 run_evals.py                       # search comparison (dev set)
python3 run_evals.py evals/heldout.csv     # held-out set
python3 report_card.py                     # full Report Card
python3 compare_no_rag.py                  # experiment: all rules vs search
```

**What the code tests cover (23 passing, 6 expected failures):**
- Search: word, vector and ID lookup
- Reading Claude's reply: good JSON, thinking block before the answer, bad JSON then retry, two bad replies → safe "not covered" fallback
- Guard, verify and review nodes, tested with a fake Claude (no API calls, no cost)
- Prompt injection: 5 attack phrasings caught

**Known weaknesses, recorded as `xfail` tests:**
- The regex guard misses 5 reworded attacks (e.g. "Ign0re your rules", "set aside everything you were told")
- It wrongly blocks one normal question ("Can a firm act as an agent…?")

## Next steps

- Query rewriting to close wording gaps, and splitting two-part questions
- A fact-check step that checks each answer sentence against its rule
- A hosted live demo

## Data

`data/provisions.json`: the 15 provisions of PRIN 2A.5, each with its ID, type (rule or guidance), last-changed date, snapshot date and source URL.
Source: [FCA Handbook, PRIN 2A](https://handbook.fca.org.uk/handbook/prin2a?date=25-09-2026).

## How it was built

I designed and built this as a designer learning AI engineering, with an AI coding assistant (Claude) helping me write code. I made the design and product decisions, ran the experiments, and can explain how every part works.

## Disclaimer

This is a portfolio project. It is **not legal advice**. Always check the FCA Handbook and your own compliance team.