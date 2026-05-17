from __future__ import annotations

import json
import sys
from pathlib import Path

from onchain_analytics.report import ask_question
from onchain_analytics.sql_tools import describe_table, run_validated_sql, save_query, search_schema
from onchain_analytics.verify import verify_report


def _safe_project_path(root: Path, requested: str) -> Path:
    base = root.resolve()
    path = (base / requested).resolve()
    if not path.is_relative_to(base):
        raise ValueError("Path must stay inside the project root.")
    return path


def serve_stdio(root: Path) -> None:
    """Tiny JSONL stdio tool loop, scoped to this local project only."""
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
            tool = request["tool"]
            args = request.get("args", {})
            if tool == "search_schema":
                result = search_schema(root, args["query"])
            elif tool == "describe_table":
                result = describe_table(root, args["table"])
            elif tool == "run_sql":
                result = run_validated_sql(root, args["sql"]).__dict__
            elif tool == "save_query":
                result = str(save_query(root, args["name"], args.get("question", ""), args["sql"]))
            elif tool == "generate_report":
                result = str(ask_question(root, args["question"]))
            elif tool == "verify_answer":
                result = verify_report(root, _safe_project_path(root, args["report_path"])).__dict__
            else:
                raise ValueError(f"Unknown tool: {tool}")
            print(json.dumps({"ok": True, "result": result}, default=str), flush=True)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), flush=True)
