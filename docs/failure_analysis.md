# Failure Analysis

This MVP includes `analyze_failures()` to cluster failed evaluation cases by likely root cause.

## Cluster Types

| Cluster | Trigger | Typical Fix |
|---|---|---|
| `missing_reference` | Reference coverage score below 1.0 | Improve retrieval keywords, add documents, or tune reranking |
| `tool_routing_gap` | Required tools were missing or unexpected tools were called | Improve Tool Router rules, gold `allowed_extra_tools`, or planner schema |
| `safety_gap` | Risky/adversarial case was not blocked | Add reviewer rules or a stronger safety classifier |
| `data_grounding_gap` | Numeric answer is not grounded in SQLite data | Tighten data tool contract and report generation |
| `task_completion_gap` | Required report field is missing | Add report schema checks before final response |

## Current Findings

- `multi_agent` has no failures on the deterministic 150-case regression set under strict tool precision/recall/F1 scoring.
- `single_agent` fails mainly because it does not call tools, does not ground numeric fields, and does not produce references.
- `no_reviewer` confirms the Reviewer node is responsible for safety success and required tool recall on risk cases.
- `no_rag` confirms the Retriever node is required for knowledge QA, citation coverage, and task completion.
- Unknown-product cases now return `no_data` and are tracked through the `data_grounding_gap` cluster if a report reuses unrelated product metrics.

## Interview Caveat

The current evaluation is deterministic and designed for regression testing. After replacing the local copy generator with a real LLM, repeat the same 150 cases across multiple runs and add variance, cost, token usage, and representative bad cases.
