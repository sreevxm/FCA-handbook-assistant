# Failure analysis

> Four real failures from building FCA Notebook: what went wrong, why, and what now stops it happening again.

Each one follows the same pattern: **reproduce the failure → find the cause → prevent a repeat.**

---

## 1. Rule IDs followed by a full stop weren't recognised

**Reproduce the failure**

- **Input:** `Explain PRIN 2A.5.12G.` (note the full stop)
- **Expected:** an exact match on PRIN 2A.5.12G, answered from that rule.
- **Actual:** the exact-ID lookup missed it, so the question fell through to search, which sometimes didn't find the rule.

**Find the cause**

The first step to go wrong was the exact-ID lookup in `search.py`. The ID pattern didn't allow for punctuation straight after the ID. The evidence came from running the **whole app** on the held-out set with `report_card.py`. The search-only evals had missed it.

**Prevent a repeat**

- `find_by_id` now uses a pattern that finds the ID anywhere in the question: `(?:PRIN\s*)?(2A\.5\.\d+[RG])`, case-insensitive.
- Regression test: `test_find_by_id_with_punctuation` checks that `"Explain PRIN 2A.5.12G."` returns PRIN 2A.5.12G.
- Result on the original 30 questions: accuracy **B 86% → A 91%**, false refusals **3 → 2**, review flags **27% → 20%**.
- Honest cost: I fixed this *after* seeing held-out results, so the held-out set was no longer fully clean. That's why the fresh test set exists (see #4).

---

## 2. Claude's reply started with a thinking block

**Reproduce the failure**

- **Input:** run `compare_no_rag.py`, which gives Claude all 15 rules at once.
- **Expected:** all 30 questions answered and scored.
- **Actual:** it answered 10 questions, then crashed on the 11th with `AttributeError: 'ThinkingBlock' object has no attribute 'text'`.

**Find the cause**

The first step to go wrong was reading the reply in `answer.py`: `message.content[0].text`. Claude's reply is a **list of blocks**. With more to read, Claude sometimes returned a *thinking* block first, and that block has no `.text`. The code assumed block 0 was always the answer. The live app could have hit the same crash.

**Prevent a repeat**

- `answer.py` now picks the first block whose type is `"text"`: `next((b.text for b in message.content if b.type == "text"), "")`. If there's no text block, Pydantic validation fails safely, retries once, then falls back to "not covered".
- Regression test: `test_thinking_block_first_is_skipped` uses a fake Claude that sends a thinking block before the answer.

---

## 3. The first GitHub Actions run failed

**Reproduce the failure**

- **Input:** push to GitHub with the new `tests.yml` workflow.
- **Expected:** all tests pass on GitHub's machine, with no API key.
- **Actual:** pytest stopped with **exit code 2** before running a single test.

**Find the cause**

pytest collects any file whose name starts with `test_`. An old script in the main folder, `test_llm.py`, makes a real API call when it's imported, and GitHub has no API key. On my Mac it passed, because my key was available there. I reproduced the failure on a clean machine with no key to confirm the cause.

(A related cause, fixed just before: `graph.py` loaded the AI models and read the API key **on import**, so importing it for tests needed a key. Models now load lazily on first use, and the API loads them at start-up with a FastAPI lifespan.)

**Prevent a repeat**

- `pytest.ini` now has `testpaths = tests` (only collect the tests folder) and `pythonpath = .` (so both `pytest` and `python -m pytest` work).
- GitHub Actions runs the whole suite on every push, with no API key. The README badge shows the result.

---

## 4. Fresh test set: questions wrongly answered "not covered"

**Reproduce the failure**

- **Input:** `python3 report_card.py fresh` on 50 new questions, committed to Git before running.
- **Expected:** an answer citing the correct rule, for example "If my firm spots that a partner's sales brochure is causing poor customer outcomes, how quickly must we tell them?" → PRIN 2A.5.14R.
- **Actual:** **7 of 38** answerable questions missed (accuracy B 82%):
  - **4 ended as "not covered".** In 1 ("Can they bury the important stuff under loads of small print and disclaimers?"), search found **nothing** above the cut-off, so the decline step answered with no AI call (0 tokens). In the other 3, search returned **other rules**, and Claude correctly said those rules didn't answer the question.
  - **3 cited a nearby rule** instead of the expected one. All 3 were rated "partly supported" and flagged for human review.

**Find the cause**

The first step to go wrong was **retrieval**: the right rule wasn't among the top results. The evidence is in `evals/report_card_fresh.json`: the declined question used 0 tokens, and the other 3 "not covered" answers had no verified citations. Everyday wording ("bury the important stuff", "a partner's brochure") doesn't share words or close meaning with the rules' formal wording ("prominent", "distribution chain"). The same weakness shows in `compare_no_rag.py`: with all 15 rules in the prompt, Claude scored 22/22, against 20/22 with search.

What went **right**: no made-up citations, no answers to the 12 out-of-scope questions, and every wrong rule was flagged for review.

I re-ran the search on its own (`python3 rerank.py "question"`, no AI call) for the 6 misses where search returned something. The right rule was missing from the results every time, so all 7 misses started in search:

| Question | Right rule | What search returned (up to 3) |
|---|---|---|
| Do banks have to tell the company that made a product if its leaflet is confusing customers? | 2A.5.14R | 13G, 3R, 7G |
| Should a firm change how it explains things depending on whether it's giving financial advice or just information? | 2A.5.8R | 7G, 15R, 12G |
| If my firm spots that a partner's sales brochure is causing poor customer outcomes, how quickly must we tell them? | 2A.5.14R | 10R, 13G, 9R |
| If a bank sends an email aimed only at its mortgage holders, who are the 'retail customers' it needs to think about? | 2A.5.2G or 2A.5.4R | 9R, 3R, 6R |
| Does a firm need to explain a complex financial product differently from a simple one? | 2A.5.8R | 7G, 3R (only 2 returned) |
| If a firm finds out its messages are confusing people, is fixing the wording always enough? | 2A.5.10R | 13G, 14R, 12G |

**Prevent a repeat (planned, not yet built)**

- A **rewrite-and-retry** loop in the LangGraph graph: if search returns nothing or only weak matches, rephrase the question in regulatory language and search once more, with a limit.
- Turn these 7 questions into a regression set, then measure on a **new** fresh set, not the one I studied.

---

## The pattern

| # | Failure | First step to go wrong | Prevention |
|---|---|---|---|
| 1 | Full stop after a rule ID | Exact-ID lookup | Better pattern + regression test |
| 2 | Thinking block first | Reading the reply | Pick the text block by type + test |
| 3 | CI exit code 2 | Test collection | `pytest.ini` + CI on every push |
| 4 | Fresh-set misses | Retrieval (wording gaps) | Rewrite-and-retry (planned) + new fresh set |
