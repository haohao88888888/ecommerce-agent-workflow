# Resume Bullets

Use only metrics that can be reproduced with:

```powershell
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

## Strong Version

- 基于 FastAPI + LangGraph StateGraph + SQLite 实现电商运营 Agent Workflow MVP，设计 Planner/Tool Router/Data Analyst/RAG Retriever/Copywriter/Reviewer/Report Writer 多节点流程，支持异步任务提交、状态轮询、工具调用重试、SQLite trace 和报告生成。
- 构建 150 条离线评测集和 42 条固定人工抽检黄金子集，覆盖数据分析、知识库问答、多工具任务、文案生成、合规审核、边界场景和对抗样例；统计工具调用成功率、引用覆盖率、任务完成率、安全拦截率、数据准确率和 P50/P95 延迟。
- 将 RAG 从字符打分升级为 SQLite FTS5/BM25 检索并保留 fallback；为 LLM copywriter 增加 prompt version、token/cost 估算、fallback reason 和模型元数据审计，支持 OpenAI-compatible provider 与 deterministic offline 模式。
- 设计 single-agent baseline 与 no-reviewer/no-rag/no-cache 消融实验；本地 150-case `multi_agent` 评测达到工具调用、引用覆盖、任务完成、安全审核和数据准确率均 `1.0000`，并沉淀失败聚类和 CI 质量门禁。

## Conservative Version

- 复现并改造电商运营 Agent Workflow MVP，使用 FastAPI + LangGraph + SQLite 串联商品活动数据查询、FTS5 知识库检索、运营文案生成、风险审核和节点级 trace。
- 设计 150 条离线评测样例、42 条人工抽检子集和 baseline/消融实验，围绕工具调用、引用覆盖、任务完成、安全审核和数据准确性输出可复现评测报告。
