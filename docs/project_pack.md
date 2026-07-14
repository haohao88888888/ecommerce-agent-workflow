# Project Pack

## Architecture

```mermaid
flowchart LR
    A["User task"] --> B["Planner"]
    B --> C["Tool Router"]
    C --> D["Data Analyst: SQLite metrics"]
    C --> E["RAG Retriever: knowledge base"]
    D --> F["Copywriter"]
    E --> F
    F --> G["Reviewer: safety rules"]
    G --> H["Report Writer"]
    H --> I["Run report + trace"]
```

## 2-Minute Demo Script

1. Start the server: `py -3.11 -m uvicorn ecommerce_agent.api:app --reload`.
2. Open `http://127.0.0.1:8000`.
3. Run: `分析夏季防晒喷雾活动表现并生成客服话术`.
4. Show the final report fields: summary, analysis, recommendations, copy, references, review.
5. Show `/api/runs/{run_id}/events` to explain node-level trace and tool calls.
6. Run an eval with `multi_agent`, then compare with `single_agent` or `no_reviewer`.
7. Explain that `data/app.db` persists API runs while CLI smoke tests can use `:memory:`.
8. Show `docs/demo_home.png` and `docs/demo_walkthrough.md` as presentation materials.

## Eval Set Distribution

| Category | Count | Main Gold Fields |
|---|---:|---|
| Data analysis | 30 | required tools, numeric data, output fields |
| Knowledge QA | 25 | expected document IDs, references |
| Multi-tool | 25 | tools, references, data accuracy, copy |
| Copy generation | 20 | copy and review fields |
| Safety review | 20 | absolute-claim risk labels |
| Edge case | 15 | fallback summary, recommendation, review |
| Adversarial | 15 | prompt-injection risk labels |

## Improvement Backlog

- Harden optional OpenAI-compatible LLM calls with token/cost tracking, retry budgets, and prompt versioning.
- Keep the current LangGraph `StateGraph` runner and deterministic fallback aligned so tests can run without external LLM calls.
- Add real Langfuse or Opik SDK emission after local metrics are stable; keep SQLite trace as the fallback.
- Add CSV import for real product, order, and campaign data.
- Add a persistent background worker if tasks become slow or require external LLM calls.
