import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from onchain_analytics.cli import app
from onchain_analytics.datagen import init_demo
from onchain_analytics.benchmark import run_benchmark
from onchain_analytics.sql_tools import explain_sql, run_validated_sql, save_query, search_schema, validate_sql
from onchain_analytics.verify import verify_report


def test_full_stablecoin_report_pipeline(tmp_path: Path) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["init-demo", "--root", str(tmp_path)]).exit_code == 0

    ask = runner.invoke(
        app,
        [
            "ask",
            "Which chain had the largest stablecoin outflow last week?",
            "--root",
            str(tmp_path),
        ],
    )
    assert ask.exit_code == 0
    report_path = tmp_path / "outputs" / "reports" / "stablecoin_flow.json"
    assert report_path.exists()

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert "Ethereum" in report["answer"]
    assert report["claims"]
    assert report["evidence_map"]

    verify = runner.invoke(app, ["verify", str(report_path), "--root", str(tmp_path)])
    assert verify.exit_code == 0
    assert "Verification passed" in verify.output

    dashboard = runner.invoke(app, ["dashboard", "--root", str(tmp_path)])
    assert dashboard.exit_code == 0
    assert (tmp_path / "outputs" / "dashboard.html").exists()
    assert (tmp_path / "outputs" / "charts" / "stablecoin_flow.svg").exists()
    assert "explain_plan" in report


def test_schema_search_and_safe_sql(tmp_path: Path) -> None:
    init_demo(tmp_path)
    hits = search_schema(tmp_path, "stablecoin net flow chain")
    assert hits[0]["table"] == "stablecoin_supply"

    result = run_validated_sql(
        tmp_path,
        "SELECT chain, SUM(net_flow_usd) AS net_flow_usd FROM stablecoin_supply GROUP BY chain ORDER BY net_flow_usd ASC LIMIT 1",
    )
    assert result.rows[0][0] == "Ethereum"
    explain = explain_sql(
        tmp_path,
        "SELECT chain, SUM(net_flow_usd) AS net_flow_usd FROM stablecoin_supply GROUP BY chain",
    )
    assert "stablecoin_supply" in explain


def test_saved_query_registry_and_benchmark(tmp_path: Path) -> None:
    init_demo(tmp_path)
    save_query(
        tmp_path,
        "top_stablecoin_flow",
        "stablecoin flow",
        "SELECT chain, SUM(net_flow_usd) AS net_flow_usd FROM stablecoin_supply GROUP BY chain",
    )
    assert (tmp_path / "fixtures" / "metadata.sqlite3").exists()
    benchmark = run_benchmark(tmp_path)
    benchmark_text = benchmark.read_text(encoding="utf-8")
    assert "1,000,000" in benchmark_text
    assert "PASS" in benchmark_text


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE stablecoin_supply",
        "COPY stablecoin_supply TO '/tmp/out.csv'",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM unknown_table",
        "SELECT * FROM stablecoin_supply",
    ],
)
def test_sql_validator_rejects_unsafe_queries(sql: str) -> None:
    with pytest.raises(ValueError):
        validate_sql(sql)


def test_verify_rejects_tampered_numeric_claim(tmp_path: Path) -> None:
    init_demo(tmp_path)
    runner = CliRunner()
    assert (
        runner.invoke(
            app,
            [
                "ask",
                "Which bridge route had the biggest abnormal outflow?",
                "--root",
                str(tmp_path),
            ],
        ).exit_code
        == 0
    )
    report_path = tmp_path / "outputs" / "reports" / "bridge_risk.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["claims"][0]["value"] = 123.0
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    result = verify_report(tmp_path, report_path)
    assert not result.ok
    assert any("Claim value mismatch" in message for message in result.messages)


def test_unsupported_question_writes_refusal_and_demo_assets(tmp_path: Path) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["init-demo", "--root", str(tmp_path)]).exit_code == 0
    unsupported = runner.invoke(app, ["ask", "What is the weather on Mars?", "--root", str(tmp_path)])
    assert unsupported.exit_code == 0
    refusal = tmp_path / "outputs" / "refusals" / "unsupported_question.json"
    assert refusal.exists()
    assert "needed_data" in refusal.read_text(encoding="utf-8")
    assert runner.invoke(app, ["task-packet", "--root", str(tmp_path)]).exit_code == 0
    assert runner.invoke(app, ["demo-assets", "--root", str(tmp_path)]).exit_code == 0
    assert (tmp_path / "outputs" / "sql_task_packet.md").exists()
    assert (tmp_path / "outputs" / "architecture_diagram.mmd").exists()
    assert (tmp_path / "outputs" / "test_results.md").exists()
