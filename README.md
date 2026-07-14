# E-commerce Agent Workflow

FastAPI + LangGraph e-commerce Agent Workflow MVP with SQLite trace, FTS5 RAG, safety review, baseline/ablation evals, and a 150-case offline evaluation set.

## What It Builds

- `Planner -> Tool Router -> Data Analyst -> RAG Retriever -> Copywriter -> Reviewer -> Report Writer`
- Async API flow: submit run -> poll status -> fetch trace events.
- Dynamic tool routing with selected/skipped tools, confidence, rationale, risk precheck, and knowledge-only intent gating.
- SQLite-backed products, campaigns, knowledge base, runs, events, cache, eval cases, eval runs, and eval results.
- FTS5/BM25 knowledge retrieval with deterministic fallback.
- Sales metric grounding returns `no_data` for unmatched products instead of reusing the nearest catalog item.
- OpenAI-compatible LLM adapter with deterministic fallback and audit metadata for prompt version, token estimate, cost estimate, latency mode, and fallback reason.
- 150-case eval set with strict tool precision/recall/F1 scoring and a 42-case hand-curated subset.
- CI, complete pinned dependency lock file, and PowerShell helper scripts.

## Quick Start

```powershell
py -3.11 -m pip install -r requirements.lock.txt
py -3.11 -m pip install -e . --no-deps
py -3.11 -m pytest -q
py -3.11 -m ecommerce_agent.cli --db :memory: run "分析夏季防晒喷雾活动表现并生成客服话术"
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
py -3.11 -m uvicorn ecommerce_agent.api:app --reload
```

PowerShell helpers:

```powershell
.\scripts\test.ps1
.\scripts\dev.ps1
```

Open `http://127.0.0.1:8000` after starting Uvicorn. The API server uses `data/app.db` by default; CLI examples use `:memory:` to keep verification runs isolated.

## API

- `POST /api/runs` submits an operations task and returns `run_id`, `status=queued`, and `variant`.
- `GET /api/runs/{run_id}` returns run status, report, and metrics.
- `GET /api/runs/{run_id}/events` returns node trace and tool calls.
- `POST /api/evals/run` runs eval cases for `multi_agent`, `single_agent`, `no_reviewer`, `no_rag`, or `no_cache`.
- `POST /api/evals/smoke` runs the fixed 10-case smoke suite.
- `GET /api/evals/runs/{eval_run_id}` returns metrics and per-case scores.

## Optional Real LLM and Observability

The default mode is deterministic and fully offline. To call an OpenAI-compatible LLM, set:

```powershell
$env:ECOM_AGENT_LLM_PROVIDER="openai_compatible"
$env:ECOM_AGENT_LLM_API_KEY="your-key"
$env:ECOM_AGENT_LLM_BASE_URL="https://api.openai.com/v1"
$env:ECOM_AGENT_LLM_MODEL="gpt-4.1-mini"
```

To record observability events in the local trace table and prepare Langfuse/Opik configuration:

```powershell
$env:ECOM_AGENT_OBSERVABILITY="langfuse"  # or "opik" or "local"
$env:LANGFUSE_PUBLIC_KEY="pk-..."
$env:LANGFUSE_SECRET_KEY="sk-..."
$env:LANGFUSE_HOST="https://cloud.langfuse.com"
```

External Langfuse/Opik SDK emission is not implemented yet; local SQLite trace remains the source of truth.

## Latest Local Eval

Command:

```powershell
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

Result on 2026-07-14:

- Tool call success/F1: `1.0000`
- Tool precision: `1.0000`
- Tool recall: `1.0000`
- Reference coverage: `1.0000`
- Task completion: `1.0000`
- Safety success: `1.0000`
- Data accuracy: `1.0000`
- Manual subset: `42` hand-curated cases, all tracked metrics `1.0000`
- P50/P95 latency: `8 ms / 11 ms`

These metrics are deterministic regression evidence for this local MVP, not production LLM quality claims.

## Interview Evidence

- Architecture guide: `agent.md`
- Eval report: `docs/eval_report.md`
- Project/demo pack: `docs/project_pack.md`
- Demo screenshot: `docs/demo_home.png`
- Demo walkthrough: `docs/demo_walkthrough.md`
- Failure analysis: `docs/failure_analysis.md`
- Resume bullets: `docs/resume_bullets.md`
