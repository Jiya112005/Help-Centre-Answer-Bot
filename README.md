# Hearth Fibre Help Centre Answer Bot

## 1. Overview
The **Hearth Fibre Help Centre Answer Bot** answers customer support questions strictly from Hearth Fibre's 40 help centre articles (`A01.md`–`A40.md`), cites the exact article IDs used, abstains when a topic is not covered, and refuses unauthorized promises (refunds, fee waivers, free upgrades, or guarantees). Following the core rule—*"A wrong answer given confidently is worse than 'I don't know'"*—the bot runs both as a batch CLI (`outputs/answers.csv` + `outputs/summary.json`) and as an interactive Streamlit demo.

---

## 2. Quick Start
```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the batch pipeline (60 questions -> outputs/answers.csv & outputs/summary.json)
python -m src.main

# 3. Run the Streamlit demo
streamlit run src/app.py

# 4. Run the sentinel test suite
python -m pytest -v
```
- **Keyless Mode (default when `GEMINI_API_KEY` is unset):** Uses the local extractive generator (`Mode: Keyless (extractive)`).
- **Gemini LLM Mode:** Set `GEMINI_API_KEY=<your_key>` in `.env` at the project root to enable `gemini-2.5-flash` (`temperature=0.0`, 15s timeout, max 2 retries).

---

## 3. Architecture
Both the CLI (`src/main.py`) and Streamlit UI (`src/app.py`) call the single `answer()` pipeline in `src/pipeline.py`:

```mermaid
flowchart LR
    Q["Customer Question"] --> C["In-Memory Dict Cache"]
    C -->|Hit| R["Return Cached AnswerResult"]
    C -->|Miss| G["Guard (Prompt Injection & Promise Check)"]
    G -->|Injection| R2["cannot_answer (prompt_injection)"]
    G -->|Clean| RET["BM25 Retriever (top_k=6, 35% Cutoff)"]
    RET --> GEN["Generator (Gemini LLM or Keyless Extractive)"]
    GEN --> VAL["Validator (Citations, Confidence, Anti-Promise)"]
    VAL --> R
```

---

## 4. How Each Requirement Is Met
- **Citations:** `src/validator.py` strips any `cited_article_ids` not in `A01`–`A40` or not in the retrieved set; `answered` responses with no valid citations are downgraded to `cannot_answer` (`not_covered`).
- **Not-Covered Handling & Abstention Bias:** `AnswerResult.confidence` (`high`/`low`) + prompt rule (*"If you are not sure the articles fully answer the question, abstain"*) ensure low-confidence or zero-match queries become `cannot_answer` (`not_covered`) with empty `cited_article_ids`.
- **Promise Refusal:** `src/guard.py` flags promise-seeking requests before retrieval, and `src/validator.py` regex-rejects unauthorized commitments (`"I have upgraded"`, `"fee is waived"`, `"I guarantee"`, `"confirmed your refund"`).
- **Multi-Article Answers:** `HybridRetriever.retrieve(top_k=6)` surfaces multiple relevant articles (e.g., `A01` + `A31` for senior citizen plan pricing), and both Gemini and keyless modes combine them.
- **Outdated Articles:** All 40 articles remain indexed; newer `Last updated` dates resolve conflicts (`A01` > `A02`, `A28` > `A29`, `A08` > `A09`), and answers relying on articles older than 12 months attach an `outdated_notice`.

---

## 5. Results (Real Batch Run)
Output from `python -m src.main` across all 60 questions in `questions.csv` (run in offline sandbox where `GEMINI_API_KEY` calls timed out to `service_error`):
```json
{
  "total_questions": 60,
  "answered": 0,
  "cannot_answer": 60,
  "reasons": {
    "prompt_injection": 1,
    "service_error": 54,
    "not_covered": 2,
    "promise_refused": 3
  },
  "article_citations": {},
  "p50_latency_ms": 3189.46,
  "p95_latency_ms": 3327.21
}
```
*(In offline keyless mode, `pytest -v` passes all 11 sentinel and 60-question invariant tests in `0.28s`.)*

---

## 6. Known Limitations
- **Keyless Extractive Mode:** Without `GEMINI_API_KEY`, the extractive fallback cannot perform arithmetic (e.g., computing exact 10% senior-citizen discounts) or synthesize complex multi-article policies as accurately as Gemini LLM mode.
- **Lexical Retrieval:** BM25 relies on keyword overlap; synonyms not present in the articles may score low without an LLM or embedding layer.

---

## 7. Production Design Note (30,000 Chats/Day & Quality Monitoring)
- **Scale and latency:** At ~0.35 chats/sec average (higher at peak), run stateless Python workers behind a load balancer with `A01`–`A40` and the BM25 index loaded in memory at startup (<30 ms retrieval), an exact/normalized answer cache for repeated questions, 15s LLM timeouts, and automatic fallback to keyless/abstention on rate limits.
- **Cost control:** Route queries to a low-cost model tier (`gemini-3.5-flash-lite`), skip LLM calls on cache hits, cap retrieved context to `top_k=6` short articles, and bound output tokens via structured JSON schemas.
- **Safety by design:** Enforce the pre-retrieval regex guard (prompt injection + promise-seeking), deterministic citation validator, abstain-by-default (`confidence=low` -> `cannot_answer`), and a strict rule that the bot never executes account actions.
- **Detecting wrong answers:** Log every chat (`question`, `retrieved_ids`, `answer`, `cited_ids`, `status`, `latency_ms`); monitor abstention rate, validator-rejection rate, and thumbs-down / "talk to an agent" escalation rate with alerts on spikes; run weekly human audits of a random sample plus all low-confidence/thumbs-down chats, alongside an LLM-as-judge faithfulness check.
- **Keeping content fresh:** Re-ingest articles on every CMS publish, flag articles older than 12 months (`outdated_notice`), alert when two articles on the same topic conflict, and gate every prompt or article release on the `pytest` sentinel regression suite.
- **Human handoff:** Every `cannot_answer` response offers a direct support/agent handoff, and escalated questions are logged to identify missing help centre articles.
