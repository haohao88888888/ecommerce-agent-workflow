# Resume Bullets

Use only metrics that can be reproduced with:

```powershell
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
```

## Strong Version

- 基于 FastAPI + LangGraph StateGraph + SQLite 实现电商运营 Agent Workflow MVP，设计 Planner/Tool Router/Data Analyst/RAG Retriever/Copywriter/Reviewer/Report Writer 多节点流程，支持异步任务提交、状态轮询、节点级 trace、工具调用重试和本地报告生成。
- 构建 150 条离线评测集和 42 条 hand-curated regression subset，覆盖数据分析、知识库问答、多工具任务、文案生成、合规审核、边界场景和对抗样例；评分加入 tool precision/recall/F1，能惩罚额外误调用工具，而不仅统计工具覆盖率。
- 将 RAG 从字符打分升级为 SQLite FTS5/BM25 检索并保留 fallback；销售数据工具增加商品匹配阈值，未匹配商品返回 `no_data`，避免把近似商品指标写入报告。
- 为 LLM copywriter 增加 prompt version、token/cost 估算、fallback reason 和模型元数据审计，支持 OpenAI-compatible provider 与 deterministic offline 模式。
- 设计 single-agent baseline 与 no-reviewer/no-rag/no-cache 消融实验；本地 150-case `multi_agent` 评测达到 tool precision/recall/F1、引用覆盖、任务完成、安全审核和数据准确率均 `1.0000`，并通过 CI 固化 pytest、compileall、smoke eval 和 150-case eval。

## Conservative Version

- 复现并改造电商运营 Agent Workflow MVP，使用 FastAPI + LangGraph + SQLite 串联商品活动数据查询、FTS5 知识库检索、运营文案生成、风险审核和节点级 trace。
- 设计 150 条离线评测样例、42 条 hand-curated 子集和 baseline/消融实验，围绕工具 precision/recall/F1、引用覆盖、任务完成、安全审核和数据准确性输出可复现评测报告。
- 增加商品匹配阈值、未知商品 `no_data`、后台任务独立 SQLite connection、依赖 lock 和 GitHub Actions gate，使项目更接近可展示的工程化 Agent Workflow MVP。
