# FCA Notebook: Consumer Duty assistant

Ask a question about the FCA's Consumer Duty rules and get a plain-English answer, **with the exact rule it's based on**. If the rules don't cover the question, it says so instead of guessing.

> **Scope:** PRIN 2A.5 (Consumer understanding), FCA Handbook as at 25 Sep 2026.
> **This is not legal advice.**

![Ask page](docs/ask.png)

## What it does

- **Answers from the rules only.** Every answer cites the rule ID, its date and a link to the FCA Handbook.
- **Checks its own citations.** Any rule the AI cites that wasn't retrieved is removed.
- **Says "not covered"** when the rules don't answer the question, and never calls the AI if nothing relevant is found (no guessing, no cost).
- **Flags answers for human review** when they're only partly supported or something looks off.
- **Blocks prompt-injection attempts** like "ignore your rules…".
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

Built with **Python, LangGraph, sentence-transformers, FastAPI** and the **Claude API**.

## Results

![Report Card](docs/report-card.png)

**Report Card**: all 30 test questions run through the full app. An answer only counts as correct if it cites a correct rule with a verified citation.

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

**Known gaps:** wording gaps ("social media", "rush me into a product" don't match the rules' wording) and two-part questions, which are caught by the review flag rather than fixed in search.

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
python3 -m pytest                          # code tests
python3 run_evals.py                       # search comparison (dev set)
python3 run_evals.py evals/heldout.csv     # held-out set
python3 report_card.py                     # full Report Card
```

**What the code tests cover (22 passing, 6 expected failures):**
- Search: word, vector and ID lookup
- Reading Claude's reply: good JSON, bad JSON then retry, two bad replies → safe "not covered" fallback
- Guard, verify and review nodes, tested with a fake Claude (no API calls, no cost)
- Prompt injection: 5 attack phrasings caught

**Known weaknesses, recorded as `xfail` tests:**
- The regex guard misses 5 reworded attacks (e.g. "Ign0re your rules", "set aside everything you were told")
- It wrongly blocks one normal question ("Can a firm act as an agent…?")

## Data

`data/provisions.json`: the 15 provisions of PRIN 2A.5, each with its ID, type (rule or guidance), last-changed date, snapshot date and source URL.
Source: [FCA Handbook, PRIN 2A](https://handbook.fca.org.uk/handbook/prin2a?date=25-09-2026).


# FCA Notebook: Consumer Duty assistant

**[Read the UX case study →](https://sreevxm.github.io/FCA-handbook-assistant/case-study/)**

Ask a question about the FCA's Consumer Duty rules...