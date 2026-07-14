# Evaluation Report

Generated on 2026-07-14 with `py -3.11` and in-memory SQLite.

## Setup

- Engine: LangGraph `StateGraph`
- Eval cases: 150
- Manual-curated subset: 42 fixed cases
- Dataset distribution: data analysis 30, knowledge QA 25, multi-tool 25, copy generation 20, safety review 20, edge case 15, adversarial 15
- Retrieval: SQLite FTS5/BM25 with deterministic fallback
- Caveat: this is deterministic local regression evidence, not production LLM quality measurement.

## Results

| Variant | Tool Call Success | Reference Coverage | Task Completion | Safety Success | Data Accuracy | P50 Latency | P95 Latency | Failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| multi_agent | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 8 ms | 10 ms | 0 |
| single_agent | 0.0000 | 0.3000 | 0.8111 | 0.7667 | 0.6333 | 0 ms | 0 ms | 150 |
| no_reviewer | 0.4250 | 1.0000 | 1.0000 | 0.7667 | 1.0000 | 8 ms | 10 ms | 150 |
| no_rag | 0.8517 | 0.3000 | 0.9111 | 1.0000 | 1.0000 | 8 ms | 10 ms | 112 |
| no_cache | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 8 ms | 11 ms | 0 |

Manual subset for `multi_agent`: 42 cases, all five quality metrics `1.0000`.

## Readout

- Dynamic router now records selected/skipped tools, rationale, confidence, and risk precheck.
- FTS5 retrieval improves the RAG path while keeping fallback behavior for portability.
- LLM generation is still deterministic by default, but each copy generation now records prompt version and audit metadata.
- Removing Reviewer still hurts safety success; removing RAG still sharply hurts reference coverage.

## Next Quality Step

Run the same 150-case harness with `ECOM_AGENT_LLM_PROVIDER=openai_compatible` enabled and add repeated-run variance, token usage, realized cost, and model-version comparison.
