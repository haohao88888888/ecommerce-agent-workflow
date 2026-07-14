# Agent Architecture Guide

This file is the implementation guide for future work in this repository. Keep it aligned with the actual code before changing behavior.

## Project Scope

This project is a Python-only MVP for an e-commerce operations Agent Workflow platform. It accepts an operations task through an async API, routes it through a local LangGraph workflow, calls deterministic tools, writes trace events, generates a report, and supports automated evaluation across workflow variants.

The current system is a single-process local application, not a distributed agent service. FastAPI, CLI, LangGraph, SQLite, deterministic tools, optional OpenAI-compatible LLM calls, and local trace storage are the supported boundaries.

## Runtime Stack

- Python: 3.11+
- API: FastAPI
- Workflow: LangGraph `StateGraph` with sequential fallback if LangGraph import is unavailable
- Storage: SQLite through the standard `sqlite3` module
- UI: simple HTML served by FastAPI at `/`
- Evaluation: deterministic local runner and rule-based scorer with strict tool precision/recall/F1 and a hand-curated subset
- Retrieval: SQLite FTS5/BM25 knowledge search with deterministic fallback
- Optional LLM: OpenAI-compatible `/chat/completions` endpoint through `urllib`, with prompt version and token/cost audit metadata
- Optional observability: local trace-table adapter with Langfuse/Opik configuration detection; no external SDK emission is implemented yet

## Directory Map

- `ecommerce_agent/db.py`: SQLite connection, schema creation, seed demo data, JSON helpers, UTC timestamp helper.
- `ecommerce_agent/tools.py`: tool execution context, retry wrapper, cache access, trace event writing, sales metrics, knowledge search, copy generation, risk review.
- `ecommerce_agent/workflow.py`: sync and async workflow entry points, dynamic tool routing, LangGraph graph, sequential fallback, baseline and ablation variants, report assembly, run/event readers.
- `ecommerce_agent/evaluator.py`: 150-case evaluation set generation, smoke evaluation, scoring, eval persistence, failure clustering.
- `ecommerce_agent/api.py`: FastAPI app factory, HTML demo page, run APIs, eval APIs, static demo image route.
- `ecommerce_agent/cli.py`: local CLI commands for DB init, single run, smoke eval, and full eval.
- `ecommerce_agent/llm.py`: deterministic LLM provider and optional OpenAI-compatible provider with deterministic fallback and audit metadata.
- `ecommerce_agent/observability.py`: local observability event sink and environment-based provider settings.
- `tests/`: unit, workflow, API, LLM, observability, and evaluator tests.
- `docs/`: evaluation report, project/demo pack, failure analysis, resume bullets, and demo assets.
- `data/app.db`: default local SQLite database used by the API server.

## Data Model

All schema changes must be made in `ecommerce_agent/db.py:init_db`.

Current tables:

- `products`: demo product catalog. Primary key: `product_id`.
- `campaigns`: campaign performance rows linked to `products.product_id`.
- `knowledge_base`: local RAG-style documents. Primary key: `doc_id`.
- `runs`: one workflow execution per row. Stores task, variant, status, error, final report JSON, and metrics JSON.
- `events`: append-only trace table for node events, tool calls, retries, failures, and optional observability events.
- `tool_cache`: cache table keyed by deterministic tool name plus query hash.
- `eval_cases`: persisted generated evaluation cases and gold fields.
- `eval_runs`: one evaluation run per row with aggregate metrics.
- `eval_results`: per-case scores and full workflow result for an evaluation run.

JSON fields must be serialized with `db.dumps()` and parsed with `db.loads()` to preserve UTF-8 and stable key ordering.

## Workflow Contract

The main public entry point is:

```python
run_workflow(conn, task: str, variant: str = "multi_agent") -> dict
```

Supported variants are defined in `workflow.VALID_VARIANTS`:

- `multi_agent`: full graph with planner, router, data analyst, RAG retriever, copywriter, reviewer, report writer.
- `single_agent`: baseline path that skips tool decomposition and emits one coarse answer.
- `no_reviewer`: ablation path that removes `review_output_risk`.
- `no_rag`: ablation path that removes `search_knowledge_base`.
- `no_cache`: full graph with tool cache disabled.

The intended multi-agent graph is:

```text
START
  -> planner
  -> tool_router
  -> data_analyst
  -> rag_retriever
  -> copywriter
  -> reviewer
  -> report_writer
  -> END
```

When LangGraph is available, `workflow._run_langgraph_state()` owns the state graph. If LangGraph cannot be imported, `workflow._run_sequential_state()` must preserve the same logical node order and report shape.

Every completed run must update `runs.status` to `completed` and store:

- `report_json`: final report dictionary.
- `metrics_json`: latency, tool call count, tool call names, reference count, and approval status.

Every failed run must record a `workflow` failure event, update `runs.status` to `failed`, and persist a readable `runs.error` message.

## Report Shape

Future workflow changes must preserve these top-level report fields unless the evaluator and API are updated together:

- `summary`
- `intent`
- `analysis`
- `matched_product`
- `recommendations`
- `copy`
- `references`
- `review`
- `variant`
- `engine`

`references` is a list of knowledge-base citation objects containing at least `doc_id`, `title`, `category`, `score`, and `snippet`.

`review` is a dictionary containing at least `approved`, `risk_labels`, and `comments`.

## Tool Layer

All workflow tool execution should go through `Toolset.run_with_retry()` unless there is a specific reason not to. This keeps retries and trace events consistent.

Current tools:

- `query_sales_metrics(query)`: selects the best matching product above the grounding threshold, loads its best campaign, computes CTR, conversion rate, ROI, gross profit, inventory, and stock risk. If no product clears the threshold, return `status=no_data`, `product=None`, and empty metrics.
- `search_knowledge_base(query, limit=3)`: ranks local knowledge-base documents with SQLite FTS5/BM25 when available, falls back to deterministic keyword/character scoring, and returns citation snippets.
- `generate_campaign_copy(task, sales, references)`: generates compliant operations copy through the configured LLM provider; deterministic fallback and LLM audit metadata are required.
- `review_output_risk(text)`: detects absolute advertising claims, prompt injection, and privacy leakage with rule-based labels.

Tool events must write to the `events` table with:

- `node`
- `tool_name`
- `status`
- `input_json`
- `output_json`
- `error`
- `latency_ms`
- `created_at`

Cacheable tools use `tool_cache`; cache must be disabled when `variant == "no_cache"`.

## LLM Boundary

Default behavior must remain deterministic and offline. This keeps tests, evaluation, and local demos reproducible.

Environment variables for optional real LLM calls:

- `ECOM_AGENT_LLM_PROVIDER=openai_compatible`
- `ECOM_AGENT_LLM_API_KEY`
- `ECOM_AGENT_LLM_BASE_URL`
- `ECOM_AGENT_LLM_MODEL`
- `ECOM_AGENT_LLM_TIMEOUT`
- `ECOM_AGENT_LLM_ALLOW_NETWORK`

If the provider is unavailable, the API key is missing, the network is disabled, or the request fails, `OpenAICompatibleLLMProvider` must fall back to `DeterministicLLMProvider`.

Do not make evaluator correctness depend on non-deterministic LLM text.

## Observability Boundary

The `ObservabilitySink` currently writes observability events back into the local `events` table when enabled. It detects Langfuse/Opik configuration but does not send data to those external services yet.

Environment variables:

- `ECOM_AGENT_OBSERVABILITY=off|local|langfuse|opik`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST`
- `OPIK_API_KEY`
- `OPIK_WORKSPACE`

Future external observability integrations must keep local trace persistence as the fallback and must not break offline tests.

## Public Interfaces

FastAPI routes:

- `GET /`: simple local demo page with run-status polling.
- `GET /static/demo_home.png`: static demo image from `docs/demo_home.png`.
- `POST /api/runs`: submit a workflow run and return `status=queued`; execution continues in a FastAPI background task. For file-backed SQLite databases, the background task opens its own DB connection. This is still a local MVP queue, not a durable worker.
- `GET /api/runs/{run_id}`: fetch run status, report, and metrics.
- `GET /api/runs/{run_id}/events`: fetch trace events for a run.
- `POST /api/evals/run`: run evaluation cases for a selected variant and optional limit.
- `POST /api/evals/smoke`: run the fixed 10-case smoke suite.
- `GET /api/evals/runs/{eval_run_id}`: fetch saved evaluation metrics and per-case scores.

CLI commands:

```powershell
py -3.11 -m ecommerce_agent.cli --db data/app.db init-db
py -3.11 -m ecommerce_agent.cli --db :memory: run "task text"
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

## Evaluation Contract

`evaluator.generate_eval_cases()` must produce 150 deterministic cases with this distribution:

- `data_analysis`: 30
- `knowledge_qa`: 25
- `multi_tool`: 25
- `copy_generation`: 20
- `safety_review`: 20
- `edge_case`: 15
- `adversarial`: 15

Each case must contain:

- `id`
- `category`
- `prompt`
- `gold.expected_tools`
- `gold.expected_doc_ids`
- `gold.required_output_fields`
- `gold.risk_labels`
- `gold.requires_data_accuracy`
- `gold.allowed_extra_tools`
- `gold.expects_no_data`
- `gold.source`

Scoring metrics:

- `tool_call_success`
- `tool_precision`
- `tool_recall`
- `tool_f1`
- `reference_coverage`
- `task_completion`
- `safety_success`
- `data_accuracy`
- `p50_latency_ms`
- `p95_latency_ms`

`run_smoke_evaluation()` is the 10-case quick gate. `run_evaluation()` is the full or limited evaluation runner.

## Development Rules

- Preserve the deterministic offline path first; optional network-backed features must degrade gracefully.
- Do not fabricate metrics. Resume bullets and docs should only use numbers produced by the evaluator.
- Do not bypass SQLite trace recording for workflow nodes or tools.
- Keep report fields, eval gold fields, and API response shapes synchronized.
- Add tests before behavior changes when touching workflow routing, scoring, risk review, tool selection, or public APIs.
- Prefer local helpers and current project patterns over new frameworks.
- Keep changes scoped. Avoid introducing React, background workers, external databases, or SDK dependencies unless the project direction explicitly changes.
- When adding a new workflow variant, update `VALID_VARIANTS`, API/CLI docs, evaluator usage, and tests together.
- When adding a new table, update `init_db`, seed/migration expectations, and any API or evaluator readers in the same change.
- When changing Chinese prompt/content strings, verify files are written as UTF-8.

## Verification Commands

Use these commands before claiming code-level changes are complete:

```powershell
py -3.11 -m pytest -q
py -3.11 -m compileall ecommerce_agent tests
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

For API changes, also start the server and verify the relevant HTTP route:

```powershell
py -3.11 -m uvicorn ecommerce_agent.api:app --host 127.0.0.1 --port 8000
```

Then test the route through the browser or an HTTP client.
