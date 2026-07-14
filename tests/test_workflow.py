from ecommerce_agent.db import connect_db, init_db, seed_demo_data
from ecommerce_agent.workflow import run_workflow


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
