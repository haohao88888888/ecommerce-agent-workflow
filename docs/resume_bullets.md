# Resume Bullets

Use the measured numbers only after you can reproduce them locally with `py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150`.

## Strong Version

- 基于 FastAPI + LangGraph StateGraph + SQLite 实现电商运营多智能体工作流，设计 Planner-Tool Router-Reviewer 状态图，支持数据查询、RAG 检索、运营文案生成、风险审核、失败重试和节点 trace 追踪。
- 构建 150 条电商运营评测集，覆盖数据分析、知识库问答、多工具调用、合规审核、边界场景和对抗样例，统计工具调用成功率、引用覆盖率、任务完成率、安全拦截率、数据准确率和 P50/P95 耗时。
- 设计单 Agent baseline 与多 Agent 消融实验，对比无 Reviewer、无 RAG 引用、无缓存等版本，并对失败样例进行 root-cause 聚类，形成 Agent 工作流质量门禁。

## Conservative Version

- 复现并改造电商运营多智能体工作流 MVP，使用 FastAPI + LangGraph + SQLite 串联商品活动数据查询、知识库检索、运营文案生成和风险审核，并保留节点级 trace。
- 设计 150 条离线评测样例和 baseline/消融实验，围绕工具调用、引用覆盖、任务完成、安全审核和数据准确性输出评测报告。
