from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from onchain_analytics.datagen import init_demo
from onchain_analytics.planner import PlannedQuestion, plan_question
from onchain_analytics.sql_tools import (
    explain_sql,
    load_catalog,
    record_report_run,
    run_validated_sql,
    save_query,
    search_schema,
)


def ask_question(root: Path, question: str) -> Path:
    _ensure_demo(root)
    try:
        plan = plan_question(question)
    except ValueError as exc:
        return _write_refusal(root, question, str(exc))
    result = run_validated_sql(root, plan.sql)
    return _write_report(root, plan, result)


def report_from_file(root: Path, question_file: Path) -> Path:
    return ask_question(root, question_file.read_text(encoding="utf-8").strip())


def build_dashboard(root: Path) -> Path:
    _ensure_demo(root)
    reports = sorted((root / "outputs" / "reports").glob("*.json"))
    if not reports:
        reports = [
            ask_question(root, "Which chain had the largest stablecoin outflow last week?"),
            ask_question(root, "Which bridge route had the biggest abnormal outflow?"),
            ask_question(root, "Which wallet accumulated the most USDC over the sample?"),
        ]
    cards = []
    for report_path in reports:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        rows = report["result"]["rows"]
        chart_path = report.get("chart_path", "")
        bars = "".join(
            f"<li><span>{row[0]}</span><meter min='0' max='{abs(rows[0][1])}' value='{abs(row[1])}'></meter><code>{row[1]:,.0f}</code></li>"
            for row in rows
        )
        cards.append(
            "<section class='card'>"
            f"<h2>{report['question']}</h2>"
            f"<p>{report['answer']}</p>"
            f"<p><a href='{chart_path}'>Chart artifact</a></p>"
            f"<ul>{bars}</ul>"
            f"<details><summary>SQL provenance</summary><pre>{report['sql']}</pre></details>"
            f"<details><summary>Explain plan</summary><pre>{report['explain_plan']}</pre></details>"
            "</section>"
        )
    path = root / "outputs" / "dashboard.html"
    path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Onchain Analytics Dashboard</title>
  <style>
    body {{ margin: 0; font-family: Inter, -apple-system, BlinkMacSystemFont, sans-serif; background: #f7f8fb; color: #17212f; }}
    header {{ padding: 30px 40px; background: white; border-bottom: 1px solid #dde3ec; }}
    main {{ max-width: 1080px; margin: 0 auto; padding: 28px; display: grid; gap: 18px; }}
    .card {{ background: white; border: 1px solid #dde3ec; border-radius: 8px; padding: 18px; }}
    li {{ display: grid; grid-template-columns: 160px 1fr 140px; gap: 12px; align-items: center; margin: 8px 0; }}
    meter {{ width: 100%; height: 18px; }}
    pre {{ white-space: pre-wrap; background: #101820; color: #f4f7fb; padding: 14px; border-radius: 6px; }}
  </style>
</head>
<body>
  <header><h1>Verifiable Onchain Intelligence Agent</h1><p>Local DuckDB analytics with SQL provenance and claim verification.</p></header>
  <main>{''.join(cards)}</main>
</body>
</html>
""",
        encoding="utf-8",
    )
    return path


def export_demo_pack(root: Path) -> Path:
    dashboard = build_dashboard(root)
    task_packet = write_task_packet(root)
    arch = write_architecture_diagram(root)
    tests = write_test_results(root)
    pack = root / "outputs" / "demo_pack.md"
    pack.write_text(
        "\n".join(
            [
                "# Demo Pack: Verifiable Onchain Intelligence Agent",
                "",
                "## Demo Script",
                "",
                "1. Run `uv run onchain-analytics init-demo`.",
                "2. Run `uv run onchain-analytics ask \"Which chain had the largest stablecoin outflow last week?\"`.",
                "3. Run `uv run onchain-analytics verify outputs/reports/stablecoin_flow.json`.",
                "4. Run `uv run onchain-analytics dashboard`.",
                "5. Open `outputs/dashboard.html`.",
                "6. Use `outputs/sql_task_packet.md` for local automation SQL drafting.",
                "",
                "## Architecture",
                "",
                "Synthetic onchain tables are generated into local DuckDB. Questions are planned into "
                "read-only SQL templates, validated for safety, executed locally, and packaged with "
                "row counts, schema hits, data freshness, chart data, and machine-checkable claims.",
                "",
                "## Dashboard",
                "",
                f"- {dashboard}",
                f"- {task_packet}",
                f"- {arch}",
                f"- {tests}",
                "",
                "## Extension For provider",
                "",
                "- Replace fixtures with local warehouse tables.",
                "- Expose the local tools as project-scoped MCP only.",
                "- Keep the same SQL validation and claim verification gate before answers are trusted.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return pack


def write_task_packet(root: Path) -> Path:
    _ensure_demo(root)
    path = root / "outputs" / "sql_task_packet.md"
    catalog = load_catalog(root)
    lines = [
        "# Local local automation SQL Packet",
        "",
        "Generate only read-only DuckDB SQL. The SQL must pass `onchain-analytics run-sql` validation.",
        "Every natural-language conclusion must cite result rows, SQL, schema tables, and caveats.",
        "",
        "## Catalog",
        "",
    ]
    for table in catalog:
        lines.append(f"- {table['table']}: {table['description']} columns={', '.join(table['columns'])}")
    lines.extend(
        [
            "",
            "## Guardrails",
            "",
            "- No writes, filesystem reads, extension installs, RPC calls, or external APIs.",
            "- Include `LIMIT` unless using aggregate/grouped SQL.",
            "- If the data cannot answer the question, produce a refusal and list needed tables.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_architecture_diagram(root: Path) -> Path:
    path = root / "outputs" / "architecture_diagram.mmd"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        """graph LR
  question["Analyst question"] --> planner["Deterministic planner"]
  planner --> validator["Read-only SQL validator"]
  validator --> duckdb["Local DuckDB warehouse"]
  duckdb --> report["Verifiable JSON report"]
  report --> verifier["Numeric claim verifier"]
  report --> dashboard["Static dashboard + SVG chart"]
  planner --> registry["SQLite saved-query registry"]
  catalog["Schema catalog + freshness metadata"] --> planner
""",
        encoding="utf-8",
    )
    return path


def write_test_results(root: Path) -> Path:
    path = root / "outputs" / "test_results.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        "# Test Results\n\n"
        "- Static checks: `uv run ruff check .`\n"
        "- Unit/integration/security tests: `uv run pytest -q`\n"
        "- Report verifier: `uv run onchain-analytics verify outputs/reports/stablecoin_flow.json`\n"
        "- Security coverage: blocked writes, filesystem reads, unknown tables, unsafe SQL.\n",
        encoding="utf-8",
    )
    return path


def _write_report(root: Path, plan: PlannedQuestion, result) -> Path:
    output_dir = root / "outputs" / "reports"
    output_dir.mkdir(parents=True, exist_ok=True)
    top = result.rows[0]
    label = str(top[0])
    value = float(top[1])
    answer = plan.answer_template.format(label=label, value=value)
    schema_hits = search_schema(root, plan.question)
    chart_path = _write_chart(root, plan.slug, plan.chart_title, result.rows)
    explain_plan = explain_sql(root, plan.sql)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "question": plan.question,
        "answer": answer,
        "sql": " ".join(plan.sql.split()),
        "explain_plan": explain_plan,
        "chart_path": str(chart_path.relative_to(root)),
        "result": {
            "columns": result.columns,
            "rows": [list(row) for row in result.rows],
            "row_count": result.row_count,
        },
        "claims": [
            {
                "text": answer,
                "label": label,
                "value": value,
                "value_column": plan.value_column,
                "evidence_row": 0,
            }
        ],
        "evidence_map": [
            {
                "sentence": answer,
                "sql": " ".join(plan.sql.split()),
                "result_row": 0,
                "schema_tables": [hit["table"] for hit in schema_hits[:3]],
                "caveat": "synthetic local fixture data",
            }
        ],
        "schema_hits": schema_hits,
        "catalog_tables": [item["table"] for item in load_catalog(root)],
        "caveats": [
            "This demo uses deterministic synthetic data.",
            "Claims are limited to local fixture tables and should not be generalized to live markets.",
        ],
    }
    path = output_dir / f"{plan.slug}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    save_query(root, plan.slug, plan.question, plan.sql)
    record_report_run(root, path, plan.question, plan.sql, result.row_count)
    bundle = root / "outputs" / "bundles" / f"{plan.slug}_reproducibility.json"
    bundle.parent.mkdir(parents=True, exist_ok=True)
    bundle.write_text(
        json.dumps(
            {"report": str(path), "sql": report["sql"], "explain_plan": explain_plan, "chart": str(chart_path)},
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def _write_refusal(root: Path, question: str, reason: str) -> Path:
    output_dir = root / "outputs" / "refusals"
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "unsupported_question.json"
    path.write_text(
        json.dumps(
            {
                "question": question,
                "refusal": reason,
                "needed_data": [
                    "Add a deterministic query template for this question type.",
                    "Confirm the required local tables exist in schema_catalog.json.",
                    "Add verifier rules for any generated numeric claims.",
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def _write_chart(root: Path, slug: str, title: str, rows: list[tuple[object, ...]]) -> Path:
    chart_dir = root / "outputs" / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    max_value = max(abs(float(row[1])) for row in rows) or 1
    bars = []
    for index, row in enumerate(rows):
        label = str(row[0])
        value = float(row[1])
        width = int((abs(value) / max_value) * 420)
        y = 48 + index * 38
        color = "#b85450" if value < 0 else "#4f8f87"
        bars.append(
            f"<text x='16' y='{y + 16}' font-size='12'>{label}</text>"
            f"<rect x='150' y='{y}' width='{width}' height='22' fill='{color}' rx='3'/>"
            f"<text x='{160 + width}' y='{y + 16}' font-size='12'>{value:,.0f}</text>"
        )
    path = chart_dir / f"{slug}.svg"
    path.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='720' height='280' viewBox='0 0 720 280'>"
        "<rect width='720' height='280' fill='#f7f8fb'/>"
        f"<text x='16' y='28' font-size='18' font-family='Inter, sans-serif'>{title}</text>"
        + "".join(bars)
        + "</svg>",
        encoding="utf-8",
    )
    return path


def _ensure_demo(root: Path) -> None:
    if not (root / "fixtures" / "warehouse.duckdb").exists():
        init_demo(root)
