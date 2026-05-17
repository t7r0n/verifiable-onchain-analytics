from pathlib import Path

import typer
from rich.console import Console

from onchain_analytics.benchmark import run_benchmark
from onchain_analytics.datagen import init_demo
from onchain_analytics.mcp_like import serve_stdio
from onchain_analytics.report import (
    ask_question,
    build_dashboard,
    export_demo_pack,
    report_from_file,
    write_architecture_diagram,
    write_task_packet,
    write_test_results,
)
from onchain_analytics.sql_tools import describe_table, explain_sql, run_validated_sql, save_query, search_schema
from onchain_analytics.verify import verify_report

app = typer.Typer(help="Local verifiable onchain intelligence agent prototype.")
console = Console()


@app.callback()
def main() -> None:
    """Onchain analytics CLI."""


@app.command("init-demo")
def init_demo_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Create a deterministic local onchain warehouse."""
    paths = init_demo(root)
    console.print(f"Warehouse ready: [bold]{paths.warehouse}[/bold]")
    console.print(f"Schema catalog: [bold]{paths.catalog}[/bold]")


@app.command("search-schema")
def search_schema_command(query: str, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Search the local schema catalog."""
    for hit in search_schema(root, query):
        console.print(f"{hit['table']}: {hit['score']} - {hit['description']}")


@app.command("describe-table")
def describe_table_command(table: str, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Describe a local warehouse table."""
    console.print(describe_table(root, table))


@app.command("run-sql")
def run_sql_command(sql: str, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Run a validated read-only SQL query."""
    result = run_validated_sql(root, sql)
    console.print(result.to_markdown())


@app.command("explain-sql")
def explain_sql_command(sql: str, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Explain a validated read-only SQL query."""
    console.print(explain_sql(root, sql))


@app.command("save-query")
def save_query_command(
    name: str,
    sql: str,
    question: str = typer.Option("", "--question"),
    root: Path = typer.Option(Path("."), "--root"),
) -> None:
    """Save a validated query in the local metadata registry."""
    path = save_query(root, name, question, sql)
    console.print(f"Saved query in [bold]{path}[/bold]")


@app.command("ask")
def ask_command(question: str, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Answer a supported onchain question with SQL provenance."""
    path = ask_question(root, question)
    console.print(f"Report written: [bold]{path}[/bold]")


@app.command("report")
def report_command(question_file: Path, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Generate a report from a local question markdown file."""
    path = report_from_file(root, question_file if question_file.is_absolute() else root / question_file)
    console.print(f"Report written: [bold]{path}[/bold]")


@app.command("verify")
def verify_command(report_path: Path, root: Path = typer.Option(Path("."), "--root")) -> None:
    """Verify report claims against SQL result evidence."""
    report = verify_report(root, report_path if report_path.is_absolute() else root / report_path)
    for message in report.messages:
        console.print(message)
    if not report.ok:
        raise typer.Exit(1)


@app.command("dashboard")
def dashboard_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Build a static demo dashboard."""
    path = build_dashboard(root)
    console.print(f"Dashboard written: [bold]{path}[/bold]")


@app.command("export-demo-pack")
def export_demo_pack_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Export demo script and architecture notes."""
    path = export_demo_pack(root)
    console.print(f"Demo pack written: [bold]{path}[/bold]")


@app.command("mcp-stdio")
def mcp_stdio_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Run a local JSONL stdio tool loop without editing global MCP config."""
    serve_stdio(root)


@app.command("benchmark")
def benchmark_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Run the local analytic latency benchmark."""
    path = run_benchmark(root)
    console.print(f"Benchmark written: [bold]{path}[/bold]")


@app.command("task-packet")
def task_packet_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Write a local automation SQL task packet."""
    console.print(f"Local automation packet written: [bold]{write_task_packet(root)}[/bold]")


@app.command("demo-assets")
def demo_assets_command(root: Path = typer.Option(Path("."), "--root")) -> None:
    """Write architecture and test-result demo assets."""
    console.print(write_architecture_diagram(root))
    console.print(write_test_results(root))
