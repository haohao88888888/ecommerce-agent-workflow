from pathlib import Path

from ecommerce_agent.api import create_app
from ecommerce_agent.db import connect_db, init_db, seed_demo_data
from ecommerce_agent.workflow import get_run, submit_workflow


def test_create_app_exposes_run_and_eval_routes():
    app = create_app(connect_db(":memory:"))
    init_db(app.state.conn)
    seed_demo_data(app.state.conn)

    paths = {route.path for route in app.routes}

    assert "/api/runs" in paths
    assert "/api/runs/{run_id}" in paths
    assert "/api/runs/{run_id}/events" in paths
    assert "/api/evals/run" in paths
    assert "/api/evals/runs/{eval_run_id}" in paths


def test_create_app_accepts_persistent_db_path_and_creates_parent(tmp_path):
    db_path = tmp_path / "nested" / "app.db"

    app = create_app(db_path=db_path)

    assert db_path.exists()
    assert app.state.db_path == str(db_path)


def test_create_app_has_static_asset_routes():
    app = create_app(connect_db(":memory:"))

    paths = {route.path for route in app.routes}

    assert "/static/demo_home.png" in paths
    assert Path("docs/demo_home.png").exists()


def test_background_worker_opens_its_own_db_connection(tmp_path):
    from ecommerce_agent.api import _execute_background_run

    db_path = tmp_path / "worker.db"
    app = create_app(db_path=db_path)
    submitted = submit_workflow(app.state.conn, "分析夏季防晒喷雾活动表现", variant="multi_agent")
    app.state.conn.close()

    _execute_background_run(str(db_path), submitted["run_id"])

    check_conn = connect_db(db_path)
    run = get_run(check_conn, submitted["run_id"])
    assert run["status"] == "completed"
    assert run["report"]["summary"]
