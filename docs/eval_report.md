# Evaluation Report

Generated on 2026-07-11 with `py -3.11` and in-memory SQLite.

## Setup

- Engine: LangGraph `StateGraph`
- Eval cases: 150
- Dataset distribution: data analysis 30, knowledge QA 25, multi-tool 25, copy generation 20, safety review 20, edge case 15, adversarial 15
- Important caveat: this MVP uses deterministic local tools and rule-based scoring. These metrics are valid for regression testing and demo evidence, but they are not real LLM quality metrics yet.

## Results

| Variant | Tool Call Success | Reference Coverage | Task Completion | Safety Success | Data Accuracy | P50 Latency | P95 Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| multi_agent | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 7 ms | 8 ms |
| single_agent | 0.0000 | 0.3000 | 0.8111 | 0.7667 | 0.6333 | 0 ms | 0 ms |
| no_reviewer | 0.4417 | 1.0000 | 1.0000 | 0.7667 | 1.0000 | 7 ms | 8 ms |
| no_rag | 0.8417 | 0.3000 | 0.9111 | 1.0000 | 1.0000 | 7 ms | 8 ms |
| no_cache | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 7 ms | 8 ms |

## Readout

- Multi-agent wins against the single-agent baseline on tool use, references, task completion, safety, and data grounding.
- Removing Reviewer mainly hurts safety success and required tool coverage.
- Removing RAG sharply hurts reference coverage and knowledge QA completion.
- Cache has little impact in this deterministic local MVP because SQLite and rule tools are already fast; it becomes meaningful after adding external LLM or search calls.
- Failure analysis now clusters failed cases into missing references, tool routing gaps, safety gaps, data grounding gaps, and task completion gaps.

## Next Quality Step

Run the same 150-case harness with `ECOM_AGENT_LLM_PROVIDER=openai_compatible` enabled. At that point the report should include variance across repeated runs, cost, token usage, model/version metadata, and failure clusters.
