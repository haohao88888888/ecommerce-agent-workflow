from __future__ import annotations

import argparse
import json
from pathlib import Path

from .db import connect_db, init_db, seed_demo_data
from .evaluator import run_evaluation, run_smoke_evaluation
from .workflow import get_events, run_workflow


def main() -> None:
    parser = argparse.ArgumentParser(description="E-commerce multi-agent workflow CLI")
    parser.add_argument("--db", default="data/app.db")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db")

    run_parser = sub.add_parser("run")
    run_parser.add_argument("task")
    run_parser.add_argument("--variant", default="multi_agent")

    eval_parser = sub.add_parser("eval")
    eval_parser.add_argument("--variant", default="multi_agent")
    eval_parser.add_argument("--limit", type=int)

    smoke_parser = sub.add_parser("smoke-eval")
    smoke_parser.add_argument("--variant", default="multi_agent")

    args = parser.parse_args()
    db_path = Path(args.db)
    if db_path.parent != Path("."):
        db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect_db(db_path)
    init_db(conn)
    seed_demo_data(conn)

    if args.command == "init-db":
        print(json.dumps({"status": "initialized", "db": str(db_path)}, ensure_ascii=False, indent=2))
    elif args.command == "run":
        result = run_workflow(conn, args.task, variant=args.variant)
        result["events"] = get_events(conn, result["run_id"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "eval":
        result = run_evaluation(conn, variant=args.variant, limit=args.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "smoke-eval":
        result = run_smoke_evaluation(conn, variant=args.variant)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
