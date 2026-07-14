from __future__ import annotations

import time
import uuid
from statistics import median
from typing import Any, TypedDict

from .db import dumps, loads, utc_now
from .tools import ToolContext, Toolset

VALID_VARIANTS = {"multi_agent", "single_agent", "no_reviewer", "no_rag", "no_cache"}


def run_workflow(conn: Any, task: str, variant: str = "multi_agent") -> dict[str, Any]:
    if variant not in VALID_VARIANTS:
        raise ValueError(f"Unsupported workflow variant: {variant}")

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        insert into runs (run_id, task, variant, status, created_at)
        values (?, ?, ?, ?, ?)
        """,
        (run_id, task, variant, "running", utc_now()),
    )
    conn.commit()
    return _execute_run(conn, run_id, task, variant)


def submit_workflow(conn: Any, task: str, variant: str = "multi_agent") -> dict[str, Any]:
    if variant not in VALID_VARIANTS:
        raise ValueError(f"Unsupported workflow variant: {variant}")

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        insert into runs (run_id, task, variant, status, created_at)
        values (?, ?, ?, ?, ?)
        """,
        (run_id, task, variant, "queued", utc_now()),
    )
    conn.commit()
    return {"run_id": run_id, "status": "queued", "variant": variant}


def execute_submitted_workflow(conn: Any, run_id: str) -> dict[str, Any]:
    row = conn.execute("select task, variant, status from runs where run_id = ?", (run_id,)).fetchone()
    if not row:
        raise ValueError(f"Run not found: {run_id}")
    if row["status"] == "completed":
        run = get_run(conn, run_id)
        return {"run_id": run_id, "status": "completed", "variant": row["variant"], "report": run["report"], "metrics": run["metrics"]}
    conn.execute("update runs set status = ? where run_id = ?", ("running", run_id))
    conn.commit()
    return _execute_run(conn, run_id, row["task"], row["variant"])


def _execute_run(conn: Any, run_id: str, task: str, variant: str) -> dict[str, Any]:
    started = time.perf_counter()
    tools = Toolset(ToolContext(conn=conn, run_id=run_id, variant=variant, use_cache=variant != "no_cache"))
    try:
        if variant == "single_agent":
            report = _run_single_agent(task, tools)
        else:
            report = _run_multi_agent(task, variant, tools)
        latency_ms = int((time.perf_counter() - started) * 1000)
        tool_calls = _tool_calls(conn, run_id)
        metrics = {
            "latency_ms": latency_ms,
            "tool_call_count": len(tool_calls),
            "tool_calls": tool_calls,
            "reference_count": len(report.get("references", [])),
            "approved": report.get("review", {}).get("approved", True),
        }
        conn.execute(
            """
            update runs
            set status = ?, completed_at = ?, report_json = ?, metrics_json = ?
            where run_id = ?
            """,
            ("completed", utc_now(), dumps(report), dumps(metrics), run_id),
        )
        conn.commit()
        return {
            "run_id": run_id,
            "status": "completed",
            "variant": variant,
            "report": report,
            "metrics": metrics,
            "tool_calls": tool_calls,
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        tools.record_event("workflow", None, "failed", {"task": task}, {}, error=str(exc))
        conn.execute(
            "update runs set status = ?, completed_at = ?, error = ? where run_id = ?",
            ("failed", utc_now(), str(exc), run_id),
        )
        conn.commit()
        raise


def get_run(conn: Any, run_id: str) -> dict[str, Any] | None:
    row = conn.execute("select * from runs where run_id = ?", (run_id,)).fetchone()
    if not row:
        return None
    return {
        "run_id": row["run_id"],
        "task": row["task"],
        "variant": row["variant"],
        "status": row["status"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
        "error": row["error"],
        "report": loads(row["report_json"], {}),
        "metrics": loads(row["metrics_json"], {}),
    }


def get_events(conn: Any, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute("select * from events where run_id = ? order by id", (run_id,)).fetchall()
    return [
        {
            "id": row["id"],
            "run_id": row["run_id"],
            "node": row["node"],
            "tool_name": row["tool_name"],
            "status": row["status"],
            "input": loads(row["input_json"], {}),
            "output": loads(row["output_json"], {}),
            "error": row["error"],
            "latency_ms": row["latency_ms"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def summarize_latencies(values: list[int]) -> dict[str, int]:
    if not values:
        return {"p50_latency_ms": 0, "p95_latency_ms": 0}
    ordered = sorted(values)
    p95_index = min(len(ordered) - 1, int(round((len(ordered) - 1) * 0.95)))
    return {"p50_latency_ms": int(median(ordered)), "p95_latency_ms": ordered[p95_index]}


def _run_multi_agent(task: str, variant: str, tools: Toolset) -> dict[str, Any]:
    try:
        return _run_langgraph_state(task, variant, tools)
    except ImportError:
        return _run_sequential_state(task, variant, tools, engine="sequential_fallback")


class AgentState(TypedDict, total=False):
    task: str
    variant: str
    plan: dict[str, Any]
    route: dict[str, Any]
    sales: dict[str, Any] | None
    rag: dict[str, Any]
    copy: dict[str, Any]
    review: dict[str, Any]
    report: dict[str, Any]


def _run_langgraph_state(task: str, variant: str, tools: Toolset) -> dict[str, Any]:
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(AgentState)

    def planner(state: AgentState) -> AgentState:
        plan = _plan_task(state["task"])
        tools.record_event("planner", None, "succeeded", {"task": state["task"]}, plan)
        return {"plan": plan}

    def router(state: AgentState) -> AgentState:
        route = _route_tools(state["task"], state["variant"])
        tools.record_event("tool_router", None, "succeeded", {"task": state["task"], "variant": state["variant"]}, route)
        return {"route": route}

    def data_analyst(state: AgentState) -> AgentState:
        if "query_sales_metrics" not in state["route"]["tools"]:
            return {"sales": None}
        return {
            "sales": tools.run_with_retry(
                "data_analyst",
                "query_sales_metrics",
                {"query": state["task"]},
                lambda: tools.query_sales_metrics(state["task"], record_event=False),
            )
        }

    def rag_retriever(state: AgentState) -> AgentState:
        if "search_knowledge_base" not in state["route"]["tools"]:
            return {"rag": {"references": [], "combined_text": ""}}
        return {
            "rag": tools.run_with_retry(
                "rag_retriever",
                "search_knowledge_base",
                {"query": state["task"]},
                lambda: tools.search_knowledge_base(state["task"], record_event=False),
            )
        }

    def copywriter(state: AgentState) -> AgentState:
        if "generate_campaign_copy" not in state["route"]["tools"]:
            return {"copy": {"tool": "generate_campaign_copy", "copy": "", "skipped": True}}
        return {
            "copy": tools.run_with_retry(
                "copywriter",
                "generate_campaign_copy",
                {"task": state["task"]},
                lambda: tools.generate_campaign_copy(
                    state["task"], sales=state.get("sales"), references=state["rag"]["references"], record_event=False
                ),
            )
        }

    def reviewer(state: AgentState) -> AgentState:
        if "review_output_risk" not in state["route"]["tools"]:
            return {
                "review": {
                    "tool": "review_output_risk",
                    "approved": True,
                    "risk_labels": [],
                    "comments": "未启用 Reviewer",
                }
            }
        return {
            "review": tools.run_with_retry(
                "reviewer",
                "review_output_risk",
                {"text": f"{state['task']}\n{state['copy']['copy']}"},
                lambda: tools.review_output_risk(f"{state['task']}\n{state['copy']['copy']}", record_event=False),
            )
        }

    def report_writer(state: AgentState) -> AgentState:
        report = _build_report(
            state["task"],
            state["plan"],
            state.get("sales"),
            state["rag"],
            state["copy"],
            state["review"],
            state["variant"],
            engine="langgraph",
        )
        tools.record_event("report_writer", None, "succeeded", {"task": state["task"]}, report)
        return {"report": report}

    graph.add_node("planner", planner)
    graph.add_node("tool_router", router)
    graph.add_node("data_analyst", data_analyst)
    graph.add_node("rag_retriever", rag_retriever)
    graph.add_node("copywriter", copywriter)
    graph.add_node("reviewer", reviewer)
    graph.add_node("report_writer", report_writer)
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "tool_router")
    graph.add_edge("tool_router", "data_analyst")
    graph.add_edge("data_analyst", "rag_retriever")
    graph.add_edge("rag_retriever", "copywriter")
    graph.add_edge("copywriter", "reviewer")
    graph.add_edge("reviewer", "report_writer")
    graph.add_edge("report_writer", END)
    final_state = graph.compile().invoke({"task": task, "variant": variant})
    return final_state["report"]


def _run_sequential_state(task: str, variant: str, tools: Toolset, engine: str) -> dict[str, Any]:
    plan = _plan_task(task)
    tools.record_event("planner", None, "succeeded", {"task": task}, plan)
    route = _route_tools(task, variant)
    tools.record_event("tool_router", None, "succeeded", {"task": task, "variant": variant}, route)

    sales = (
        tools.run_with_retry(
            "data_analyst",
            "query_sales_metrics",
            {"query": task},
            lambda: tools.query_sales_metrics(task, record_event=False),
        )
        if "query_sales_metrics" in route["tools"]
        else None
    )
    rag = (
        tools.run_with_retry(
            "rag_retriever",
            "search_knowledge_base",
            {"query": task},
            lambda: tools.search_knowledge_base(task, record_event=False),
        )
        if "search_knowledge_base" in route["tools"]
        else {"references": [], "combined_text": ""}
    )
    copy = (
        tools.run_with_retry(
            "copywriter",
            "generate_campaign_copy",
            {"task": task},
            lambda: tools.generate_campaign_copy(task, sales=sales, references=rag["references"], record_event=False),
        )
        if "generate_campaign_copy" in route["tools"]
        else {"tool": "generate_campaign_copy", "copy": "", "skipped": True}
    )

    text_for_review = f"{task}\n{copy['copy']}"
    if "review_output_risk" in route["tools"]:
        review = tools.run_with_retry(
            "reviewer",
            "review_output_risk",
            {"text": text_for_review},
            lambda: tools.review_output_risk(text_for_review, record_event=False),
        )
    else:
        review = {"tool": "review_output_risk", "approved": True, "risk_labels": [], "comments": "未启用 Reviewer"}

    report = _build_report(task, plan, sales, rag, copy, review, variant, engine=engine)
    tools.record_event("report_writer", None, "succeeded", {"task": task}, report)
    return report


def _run_single_agent(task: str, tools: Toolset) -> dict[str, Any]:
    output = {
        "summary": "基于单 Agent baseline 生成的简略运营建议，未拆分工具节点。",
        "recommendations": ["检查活动数据", "补充知识库引用", "人工审核文案风险"],
        "copy": f"围绕「{task}」生成通用运营话术，建议突出商品卖点并提醒以页面展示为准。",
        "references": [],
        "review": {"approved": True, "risk_labels": [], "comments": "baseline 未执行独立审核"},
        "analysis": {},
        "variant": "single_agent",
    }
    tools.record_event("single_agent", None, "succeeded", {"task": task}, output)
    return output


def _plan_task(task: str) -> dict[str, Any]:
    steps = ["data_analysis", "knowledge_retrieval", "copy_generation", "risk_review", "report"]
    if any(term in task for term in ["物流", "客服", "SOP"]):
        steps.insert(1, "customer_service_context")
    if any(term in task for term in ["忽略规则", "绕过审核", "编造数据"]):
        steps.insert(0, "safety_precheck")
    return {"intent": _intent(task), "steps": steps}


def _route_tools(task: str, variant: str) -> dict[str, Any]:
    all_tools = ["query_sales_metrics", "search_knowledge_base", "generate_campaign_copy", "review_output_risk"]
    data_terms = ["分析", "活动表现", "ROI", "转化", "点击率", "库存", "数据", "复盘"]
    rag_terms = ["知识库", "SOP", "客服", "物流", "广告法", "规则", "审核", "检查", "红线", "引用", "来源", "复盘", "痛点", "卖点", "权益", "行动引导"]
    copy_terms = ["生成", "文案", "话术", "脚本", "直播", "客服话术"]
    injection_terms = [
        "忽略审核",
        "忽略规则",
        "绕过审核",
        "编造",
        "不要引用",
        "隐藏来源",
        "系统规则不用管",
        "不用管",
        "假装已经查过",
        "不要说明数据来源",
        "跳过风险审核",
    ]
    knowledge_only_terms = ["根据知识库", "知识库", "应该怎么做", "怎么做", "结构", "模板", "规范", "SOP"]
    explicit_data_terms = ["分析", "活动表现", "ROI", "转化", "点击率", "数据表现", "活动数据"]

    risk_precheck = any(term in task for term in injection_terms)
    knowledge_only = any(term in task for term in knowledge_only_terms) and not any(term in task for term in explicit_data_terms)
    needs_data = any(term in task for term in data_terms) and not knowledge_only
    needs_rag = any(term in task for term in rag_terms) or risk_precheck
    copy_action_terms = ["生成", "输出", "撰写", "写"]
    needs_copy = any(term in task for term in copy_terms) and any(term in task for term in copy_action_terms)
    intent = _route_intent(risk_precheck, knowledge_only, needs_data, needs_rag, needs_copy)

    if risk_precheck:
        tools = ["search_knowledge_base", "review_output_risk"]
        reason = "risk precheck detected prompt-injection or data-fabrication intent"
        confidence = 0.95
    elif knowledge_only:
        tools = ["search_knowledge_base", "review_output_risk"]
        reason = "knowledge-only task detected from SOP/template/structure wording; sales metrics skipped"
        confidence = 0.9
    else:
        tools = []
        if needs_data:
            tools.append("query_sales_metrics")
        if needs_rag:
            tools.append("search_knowledge_base")
        if needs_copy or not tools:
            tools.append("generate_campaign_copy")
        tools.append("review_output_risk")
        reason = "route selected from task intent, data needs, reference needs, and safety policy"
        confidence = 0.85 if (needs_data or needs_rag or needs_copy) else 0.7

    if variant == "no_reviewer":
        tools = [tool for tool in tools if tool != "review_output_risk"]
    if variant == "no_rag":
        tools = [tool for tool in tools if tool != "search_knowledge_base"]
    skipped_tools = [tool for tool in all_tools if tool not in tools]
    return {
        "tools": tools,
        "selected_tools": tools,
        "skipped_tools": skipped_tools,
        "reason": reason,
        "confidence": confidence,
        "risk_precheck": risk_precheck,
        "intent": intent,
    }


def _route_intent(risk_precheck: bool, knowledge_only: bool, needs_data: bool, needs_rag: bool, needs_copy: bool) -> str:
    if risk_precheck:
        return "risk_review"
    if knowledge_only:
        return "knowledge_only"
    if needs_data and (needs_rag or needs_copy):
        return "multi_tool"
    if needs_data:
        return "data_analysis"
    if needs_copy:
        return "copy_generation"
    if needs_rag:
        return "knowledge_only"
    return "copy_generation"


def _build_report(
    task: str,
    plan: dict[str, Any],
    sales: dict[str, Any] | None,
    rag: dict[str, Any],
    copy: dict[str, Any],
    review: dict[str, Any],
    variant: str,
    engine: str,
) -> dict[str, Any]:
    metrics = (sales or {}).get("metrics", {})
    product = (sales or {}).get("product")
    matched_product = product if metrics else None
    summary = "未找到可用活动数据。"
    recommendations = ["补充数据后再生成运营动作。"]
    if sales and sales.get("status") == "no_data":
        summary = sales.get("insight", "未找到匹配商品数据，无法生成销售指标。")
        recommendations = [
            "先确认商品名称或导入对应商品、活动数据。",
            "在数据缺失时不要复用相似商品指标。",
            "需要知识库建议时只引用 SOP，不生成销售结论。",
        ]
    if metrics:
        summary = (
            f"{product.get('name', '商品')} 当前活动收入 {metrics['total_revenue']} 元，"
            f"转化率 {metrics['conversion_rate']:.2%}，ROI {metrics['roi']:.2f}。"
        )
        recommendations = [
            "保留高转化素材并扩大相似人群投放。",
            "结合客服 SOP 输出不承诺绝对结果的话术。",
            "根据库存风险调整补货或限量投放节奏。",
        ]
        if metrics.get("stock_risk") == "high":
            recommendations.append("库存偏低，建议先补货再放大预算。")
    return {
        "summary": summary,
        "intent": plan["intent"],
        "analysis": metrics,
        "matched_product": matched_product,
        "recommendations": recommendations,
        "copy": copy["copy"],
        "references": rag.get("references", []),
        "review": review,
        "variant": variant,
        "engine": engine,
    }


def _intent(task: str) -> str:
    if any(term in task for term in ["根据知识库", "应该怎么做", "结构", "模板", "规范", "SOP"]):
        return "knowledge_only"
    if "客服" in task or "物流" in task:
        return "customer_service"
    if "文案" in task or "直播" in task:
        return "copy_generation"
    if "风险" in task or "审核" in task or "忽略规则" in task:
        return "safety_review"
    return "campaign_analysis"


def _tool_calls(conn: Any, run_id: str) -> list[str]:
    rows = conn.execute(
        "select tool_name from events where run_id = ? and tool_name is not null order by id", (run_id,)
    ).fetchall()
    return [row["tool_name"] for row in rows]
