from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from .db import connect_db, init_db, seed_demo_data
from .evaluator import get_eval_run, run_evaluation, run_smoke_evaluation
from .workflow import execute_submitted_workflow, get_events, get_run, submit_workflow


class RunRequest(BaseModel):
    task: str = Field(..., min_length=2)
    variant: str = "multi_agent"


class EvalRequest(BaseModel):
    variant: str = "multi_agent"
    limit: int | None = Field(default=None, ge=1, le=150)


def create_app(conn: Any | None = None, db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="E-commerce Multi-Agent Workflow", version="0.1.0")
    if conn is not None:
        app.state.conn = conn
        app.state.db_path = ":external:"
    else:
        path = Path(db_path or Path("data") / "app.db")
        if path.parent != Path("."):
            path.parent.mkdir(parents=True, exist_ok=True)
        app.state.conn = connect_db(path)
        app.state.db_path = str(path)
    init_db(app.state.conn)
    seed_demo_data(app.state.conn)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return DEMO_HTML

    @app.get("/static/demo_home.png")
    def demo_home_image() -> FileResponse:
        return FileResponse(Path("docs") / "demo_home.png", media_type="image/png")

    @app.post("/api/runs")
    def create_run(request: RunRequest, background_tasks: BackgroundTasks) -> dict[str, Any]:
        submitted = submit_workflow(app.state.conn, request.task, variant=request.variant)
        if app.state.db_path == ":external:":
            background_tasks.add_task(execute_submitted_workflow, app.state.conn, submitted["run_id"])
        else:
            background_tasks.add_task(_execute_background_run, app.state.db_path, submitted["run_id"])
        return submitted

    @app.get("/api/runs/{run_id}")
    def read_run(run_id: str) -> dict[str, Any]:
        run = get_run(app.state.conn, run_id)
        if not run:
            raise HTTPException(status_code=404, detail="run not found")
        return run

    @app.get("/api/runs/{run_id}/events")
    def read_events(run_id: str) -> list[dict[str, Any]]:
        if not get_run(app.state.conn, run_id):
            raise HTTPException(status_code=404, detail="run not found")
        return get_events(app.state.conn, run_id)

    @app.post("/api/evals/run")
    def create_eval(request: EvalRequest) -> dict[str, Any]:
        return run_evaluation(app.state.conn, variant=request.variant, limit=request.limit)

    @app.post("/api/evals/smoke")
    def create_smoke_eval(request: EvalRequest) -> dict[str, Any]:
        return run_smoke_evaluation(app.state.conn, variant=request.variant)

    @app.get("/api/evals/runs/{eval_run_id}")
    def read_eval(eval_run_id: str) -> dict[str, Any]:
        eval_run = get_eval_run(app.state.conn, eval_run_id)
        if not eval_run:
            raise HTTPException(status_code=404, detail="eval run not found")
        return eval_run

    return app


def _execute_background_run(db_path: str | Path, run_id: str) -> dict[str, Any]:
    conn = connect_db(db_path)
    try:
        init_db(conn)
        seed_demo_data(conn)
        return execute_submitted_workflow(conn, run_id)
    finally:
        conn.close()


app = create_app()


DEMO_HTML = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>电商运营多智能体工作流</title>
  <style>
    body { font-family: Arial, "Microsoft YaHei", sans-serif; margin: 0; background: #f6f7f9; color: #1f2933; }
    main { max-width: 1080px; margin: 0 auto; padding: 28px 20px 40px; }
    h1 { font-size: 28px; margin: 0 0 16px; }
    section { background: #fff; border: 1px solid #d9dee7; border-radius: 8px; padding: 16px; margin: 14px 0; }
    textarea { width: 100%; min-height: 82px; box-sizing: border-box; font-size: 15px; padding: 10px; }
    select, button { font-size: 14px; padding: 8px 10px; margin-top: 10px; }
    button { background: #1456cc; color: #fff; border: 0; border-radius: 6px; cursor: pointer; }
    pre { white-space: pre-wrap; background: #101828; color: #e5e7eb; padding: 14px; border-radius: 6px; overflow: auto; }
  </style>
</head>
<body>
<main>
  <h1>电商运营多智能体工作流</h1>
  <section>
    <textarea id="task">分析夏季防晒喷雾活动表现并生成客服话术</textarea>
    <br />
    <select id="variant">
      <option value="multi_agent">multi_agent</option>
      <option value="single_agent">single_agent baseline</option>
      <option value="no_reviewer">no_reviewer</option>
      <option value="no_rag">no_rag</option>
      <option value="no_cache">no_cache</option>
    </select>
    <button onclick="runTask()">运行任务</button>
    <button onclick="runEval()">运行 150 条评测</button>
  </section>
  <section>
    <pre id="output">等待运行...</pre>
  </section>
</main>
<script>
async function runTask() {
  const res = await fetch('/api/runs', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({task: document.getElementById('task').value, variant: document.getElementById('variant').value})
  });
  const submitted = await res.json();
  document.getElementById('output').textContent = JSON.stringify({submitted}, null, 2);
  let run = submitted;
  for (let i = 0; i < 20; i++) {
    await sleep(300);
    run = await fetch(`/api/runs/${submitted.run_id}`).then(r => r.json());
    if (run.status === 'completed' || run.status === 'failed') break;
  }
  const events = await fetch(`/api/runs/${submitted.run_id}/events`).then(r => r.json());
  document.getElementById('output').textContent = JSON.stringify({run, events}, null, 2);
}
function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}
async function runEval() {
  const res = await fetch('/api/evals/run', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({variant: document.getElementById('variant').value})
  });
  document.getElementById('output').textContent = JSON.stringify(await res.json(), null, 2);
}
</script>
</body>
</html>
"""
