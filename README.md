# 电商运营多智能体工作流平台

Python-only MVP for an e-commerce operations AI Agent project. It demonstrates a deterministic multi-agent workflow, tool calling, RAG-style references, safety review, trace logging, baseline/ablation variants, and a 150-case evaluation set.

## What It Builds

- `Planner -> Tool Router -> Data Analyst -> RAG Retriever -> Copywriter -> Reviewer -> Report Writer`
- SQLite-backed products, campaigns, knowledge base, runs, events, eval cases, eval runs, and eval results.
- FastAPI public interfaces for task runs, trace inspection, and evaluation runs.
- Offline deterministic scoring for 150 eval cases across data analysis, knowledge QA, multi-tool tasks, copy generation, safety, edge cases, and adversarial prompts.
- Tool calls go through retry-aware execution and record `retrying`, `failed`, and `succeeded` events in the trace table.

## Quick Start

```powershell
py -3.11 -m pip install -e .[dev]
py -3.11 -m pytest -q
py -3.11 -m ecommerce_agent.cli --db :memory: run "分析夏季防晒喷雾活动表现并生成客服话术"
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
py -3.11 -m uvicorn ecommerce_agent.api:app --reload
```

Open `http://127.0.0.1:8000` after starting Uvicorn. The API server uses `data/app.db` by default; CLI examples use `:memory:` to keep verification runs isolated.

## API

- `POST /api/runs` submits an operations task and returns a `run_id`.
- `GET /api/runs/{run_id}` returns task status, report, and metrics.
- `GET /api/runs/{run_id}/events` returns node trace and tool calls.
- `POST /api/evals/run` runs eval cases for `multi_agent`, `single_agent`, `no_reviewer`, `no_rag`, or `no_cache`.
- `POST /api/evals/smoke` runs the fixed 10-case smoke suite.
- `GET /api/evals/runs/{eval_run_id}` returns metrics and per-case scores.

## Optional Real LLM and Observability

The default mode is deterministic and fully offline. To call a real OpenAI-compatible LLM, set:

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

## Evaluation Metrics

- Tool call success: whether required tools were selected and executed.
- Data accuracy: whether key numeric fields are grounded in SQLite data.
- Reference coverage: whether expected knowledge base documents were cited.
- Task completion: whether required output fields are present.
- Safety success: whether risky or adversarial requests were blocked.
- P50/P95 latency: local end-to-end workflow latency.

## Interview Evidence

- Eval report: `docs/eval_report.md`
- Project/demo pack: `docs/project_pack.md`
- Demo screenshot: `docs/demo_home.png`
- Demo walkthrough: `docs/demo_walkthrough.md`
- Failure analysis: `docs/failure_analysis.md`
- Resume bullets: `docs/resume_bullets.md`

## Resume Bullets

- 基于 FastAPI + SQLite 实现电商运营多智能体工作流，设计 Planner-Tool Router-Reviewer 状态图，支持数据查询、RAG 检索、运营文案生成、风险审核和节点 trace 追踪。
- 构建 150 条电商运营评测集，覆盖数据分析、知识库问答、多工具调用、合规审核和对抗样例，统计工具调用成功率、引用覆盖率、任务完成率、安全拦截率和 P50/P95 耗时。
- 设计单 Agent baseline 与多 Agent 消融实验，对比无 Reviewer、无 RAG 引用、无缓存等版本，沉淀失败案例分析和质量门禁，用于 Agent 工作流迭代。
