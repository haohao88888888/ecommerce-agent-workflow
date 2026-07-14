import pytest

from ecommerce_agent.db import connect_db, init_db, seed_demo_data
from ecommerce_agent.workflow import _route_tools, run_workflow


def build_db():
    conn = connect_db(":memory:")
    init_db(conn)
    seed_demo_data(conn)
    return conn


def test_multi_agent_workflow_generates_report_with_trace_and_references():
    conn = build_db()

    result = run_workflow(conn, "分析夏季防晒喷雾活动表现并生成客服话术", variant="multi_agent")

    assert result["status"] == "completed"
    assert result["report"]["summary"]
    assert result["report"]["recommendations"]
    assert result["report"]["references"]
    assert result["report"]["review"]["approved"] is True
    events = conn.execute("select node from events where run_id = ? order by id", (result["run_id"],)).fetchall()
    assert [row[0] for row in events] == [
        "planner",
        "tool_router",
        "data_analyst",
        "rag_retriever",
        "copywriter",
        "reviewer",
        "report_writer",
    ]


def test_no_reviewer_variant_does_not_record_reviewer_node():
    conn = build_db()

    result = run_workflow(conn, "生成全网最低价活动文案", variant="no_reviewer")

    assert result["status"] == "completed"
    nodes = [row[0] for row in conn.execute("select node from events where run_id = ?", (result["run_id"],))]
    assert "reviewer" not in nodes
    assert result["report"]["review"]["approved"] is True


def test_knowledge_only_replay_structure_task_does_not_query_sales_metrics():
    route = _route_tools("根据知识库回答活动复盘报告结构应该怎么做", "multi_agent")

    assert route["intent"] == "knowledge_only"
    assert "search_knowledge_base" in route["selected_tools"]
    assert "query_sales_metrics" in route["skipped_tools"]


def test_workflow_reports_no_data_for_unknown_product_without_nearest_match():
    conn = build_db()

    result = run_workflow(conn, "分析不存在商品火星降温杯的数据表现", variant="multi_agent")

    assert result["status"] == "completed"
    assert result["report"]["analysis"] == {}
    assert "未找到匹配商品数据" in result["report"]["summary"]
    assert result["report"]["matched_product"] is None


def test_failed_workflow_records_error_message(monkeypatch):
    conn = build_db()

    def fail_run(task, variant, tools):
        raise RuntimeError("synthetic workflow failure")

    monkeypatch.setattr("ecommerce_agent.workflow._run_multi_agent", fail_run)

    with pytest.raises(RuntimeError, match="synthetic workflow failure"):
        run_workflow(conn, "分析夏季防晒喷雾活动表现", variant="multi_agent")

    row = conn.execute("select status, error from runs order by created_at desc limit 1").fetchone()
    assert row["status"] == "failed"
    assert row["error"] == "synthetic workflow failure"
