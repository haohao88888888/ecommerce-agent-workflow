# Evaluation Report

Generated on 2026-07-14 with `py -3.11` and in-memory SQLite.

## Setup

- Engine: LangGraph `StateGraph`
- Eval cases: 150
- Manual-curated subset: 42 hand-written regression cases
- Dataset distribution: data analysis 30, knowledge QA 25, multi-tool 25, copy generation 20, safety review 20, edge case 15, adversarial 15
- Retrieval: SQLite FTS5/BM25 with deterministic fallback
- Caveat: this is deterministic local regression evidence, not production LLM quality measurement.

## Results

| Variant | Tool F1 | Tool Precision | Tool Recall | Reference Coverage | Task Completion | Safety Success | Data Accuracy | P50 Latency | P95 Latency | Failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| multi_agent | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 8 ms | 11 ms | 0 |
| single_agent | 0.0000 | 0.0000 | 0.0000 | 0.3000 | 0.6878 | 0.7667 | 0.6333 | 0 ms | 0 ms | 150 |
| no_reviewer | 0.7264 | 1.0000 | 0.5761 | 1.0000 | 1.0000 | 0.7667 | 1.0000 | 8 ms | 10 ms | 150 |
| no_rag | 0.8179 | 1.0000 | 0.7139 | 0.3000 | 0.7895 | 1.0000 | 1.0000 | 8 ms | 11 ms | 108 |
| no_cache | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 9 ms | 12 ms | 0 |

Manual subset for `multi_agent`: 42 hand-written cases, tool precision/recall/F1, reference coverage, task completion, safety success, and data accuracy all `1.0000`.

## Readout

- Dynamic router now records selected/skipped tools, rationale, confidence, and risk precheck.
- Tool scoring now penalizes unexpected tools through precision, not only missing tools through recall.
- Unknown-product data queries return `no_data` instead of nearest-product metrics.
- FTS5 retrieval improves the RAG path while keeping fallback behavior for portability.
- LLM generation is still deterministic by default, but each copy generation now records prompt version and audit metadata.
- Removing Reviewer lowers safety success to `0.7667`; removing RAG lowers reference coverage to `0.3000`.

## Next Quality Step

Run the same 150-case harness with `ECOM_AGENT_LLM_PROVIDER=openai_compatible` enabled and add repeated-run variance, token usage, realized cost, and model-version comparison.
