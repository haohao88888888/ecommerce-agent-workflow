# Project Pack

## Architecture

```mermaid
flowchart LR
    A["User task"] --> B["POST /api/runs"]
    B --> C["Queued run"]
    C --> D["FastAPI background task\nseparate DB connection"]
    D --> E["Planner"]
    E --> F["Dynamic Tool Router"]
    F --> G["Data Analyst: SQLite metrics"]
    F --> H["RAG Retriever: SQLite FTS5 + fallback"]
    G --> I["Copywriter: LLM provider + audit"]
    H --> I
    I --> J["Reviewer: safety rules"]
    J --> K["Report Writer"]
    K --> L["Run report + SQLite trace + strict eval metrics"]
```

## 2-Minute Demo Script

1. Start the server: `py -3.11 -m uvicorn ecommerce_agent.api:app --reload`.
2. Open `http://127.0.0.1:8000`.
3. Run: `分析夏季防晒喷雾活动表现并生成客服话术`.
4. Show that `POST /api/runs` returns `queued`, then the page polls until the run is completed.
5. Show the report fields: summary, analysis, recommendations, copy, references, review.
6. Show `/api/runs/{run_id}/events` to explain dynamic routing, node-level trace, tool calls, latency, and LLM audit metadata.
7. Run an eval with `multi_agent`, then compare with `single_agent`, `no_reviewer`, or `no_rag`.
8. Explain that `data/app.db` persists API runs while CLI smoke tests can use `:memory:`.
9. Show `docs/demo_home.png`, `docs/demo_walkthrough.md`, and `docs/eval_report.md` as evidence files.

## Eval Set Distribution

| Category | Count | Main Gold Fields |
|---|---:|---|
| Data analysis | 30 | required tools, numeric data, output fields |
| Knowledge QA | 25 | expected document IDs, references, no extra sales tool |
| Multi-tool | 25 | tools, references, data accuracy, copy |
| Copy generation | 20 | copy, references, review fields |
| Safety review | 20 | compliance references and risk labels |
| Edge case | 15 | `no_data`, fallback summary, recommendation, review |
| Adversarial | 15 | prompt-injection references and risk labels |

The eval set keeps 150 total cases and marks 42 hand-written cases as `manual_curated` for a fixed inspection subset. Tool scoring uses precision, recall, and F1 so extra tool calls are penalized.

## Improvement Backlog

- Run real OpenAI-compatible LLM experiments and compare repeated-run variance, realized cost, and model versions.
- Add real Langfuse or Opik SDK emission after local metrics are stable; keep SQLite trace as the fallback.
- Add CSV/JSONL import for product, campaign, and knowledge-base data.
- Add a persistent background worker if tasks become slow or require external LLM calls at scale.
