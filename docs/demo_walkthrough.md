# Demo Walkthrough

This is the fixed 2-minute walkthrough for presenting the local MVP.

## Setup

```powershell
py -3.11 -m uvicorn ecommerce_agent.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

## Script

0:00-0:15

Show the home page. Explain that the MVP is a local FastAPI + LangGraph + SQLite Agent Workflow for e-commerce operations tasks.

0:15-0:35

Run the default task:

```text
分析夏季防晒喷雾活动表现并生成客服话术
```

Keep variant set to `multi_agent`. Point out that the API first submits a queued run and the page polls status until completion.

0:35-1:05

Show the report fields:

- `summary`: campaign revenue, conversion rate, and ROI.
- `analysis`: CTR, conversion rate, ROI, gross profit, inventory, and stock risk.
- `recommendations`: concrete operations actions.
- `copy`: generated customer-service or live-commerce wording.
- `references`: FTS5/fallback knowledge-base citations.
- `review`: safety approval and risk labels.

1:05-1:30

Scroll to the trace events. Point out that each workflow node is recorded:

- `planner`
- `tool_router`
- `data_analyst`
- `rag_retriever`
- `copywriter`
- `reviewer`
- `report_writer`

For tool events, show `tool_name`, `input`, `output`, `status`, and `latency_ms`. For copywriter output, show `prompt_version` and `llm_audit`.

1:30-1:50

Run the smoke evaluation from CLI:

```powershell
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
```

Then mention the full evaluation command:

```powershell
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

1:50-2:00

Show `docs/eval_report.md` and explain the comparison:

- `multi_agent`
- `single_agent`
- `no_reviewer`
- `no_rag`
- `no_cache`

Do not claim production LLM quality. The current report is deterministic regression evidence for the local MVP.

## Evidence Files

- `docs/demo_home.png`: demo page screenshot after one completed run.
- `docs/eval_report.md`: baseline and ablation comparison.
- `docs/failure_analysis.md`: failed-case clustering.
- `docs/resume_bullets.md`: resume-ready project bullets.
- `agent.md`: architecture and future development contract.

## Caveats To State Clearly

- The default LLM path is deterministic and offline.
- Real LLM calls require `ECOM_AGENT_LLM_PROVIDER=openai_compatible` and a valid API key.
- Langfuse/Opik integration is configuration-aware local trace support only; external SDK emission is not implemented yet.
- Metrics are valid for this fixed local eval harness, not for generalized production performance.
