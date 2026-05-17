from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {
    "blocks",
    "transactions",
    "token_transfers",
    "dex_trades",
    "stablecoin_supply",
    "wallet_labels",
    "bridge_flows",
    "protocol_events",
    "prices",
}
BLOCKED_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Copy,
    exp.Command,
)


@dataclass(frozen=True)
class SqlResult:
    columns: list[str]
    rows: list[tuple[object, ...]]
    row_count: int
    sql: str

    def to_markdown(self) -> str:
        if not self.rows:
            return "No rows."
        header = "| " + " | ".join(self.columns) + " |"
        sep = "| " + " | ".join("---" for _ in self.columns) + " |"
        body = ["| " + " | ".join(str(value) for value in row) + " |" for row in self.rows[:20]]
        return "\n".join([header, sep, *body])


def warehouse_path(root: Path) -> Path:
    return root / "fixtures" / "warehouse.duckdb"


def catalog_path(root: Path) -> Path:
    return root / "fixtures" / "schema_catalog.json"


def registry_path(root: Path) -> Path:
    return root / "fixtures" / "metadata.sqlite3"


def load_catalog(root: Path) -> list[dict[str, object]]:
    return json.loads(catalog_path(root).read_text(encoding="utf-8"))


def search_schema(root: Path, query: str) -> list[dict[str, object]]:
    words = {word.lower() for word in query.replace("_", " ").split()}
    hits = []
    for table in load_catalog(root):
        haystack = " ".join(
            [
                str(table["table"]),
                str(table["description"]),
                " ".join(str(col) for col in table["columns"]),
            ]
        ).lower()
        score = sum(1 for word in words if word in haystack)
        if score:
            hits.append({**table, "score": score})
    return sorted(hits, key=lambda row: (-int(row["score"]), str(row["table"])))


def describe_table(root: Path, table: str) -> str:
    for item in load_catalog(root):
        if item["table"] == table:
            return (
                f"{item['table']}: {item['description']}\n"
                f"Columns: {', '.join(str(col) for col in item['columns'])}"
            )
    raise ValueError(f"Unknown table: {table}")


def validate_sql(sql: str) -> None:
    parsed = sqlglot.parse_one(sql, read="duckdb")
    if not isinstance(parsed, exp.Select):
        raise ValueError("Only SELECT queries are allowed.")
    if any(isinstance(node, BLOCKED_EXPRESSIONS) for node in parsed.walk()):
        raise ValueError("Query contains a blocked SQL operation.")
    used_tables = {table.name for table in parsed.find_all(exp.Table)}
    unknown = used_tables - ALLOWED_TABLES
    if unknown:
        raise ValueError(f"Unknown or disallowed tables: {', '.join(sorted(unknown))}")
    lowered = sql.lower()
    blocked_terms = [
        "copy ",
        "install ",
        "load ",
        "attach ",
        "pragma ",
        "read_blob",
        "read_csv",
        "read_json",
        "read_ndjson",
        "read_parquet",
        "read_text",
        "csv_scan",
        "parquet_scan",
        "glob(",
        "httpfs",
    ]
    if any(term in lowered for term in blocked_terms):
        raise ValueError("Query contains a blocked filesystem or extension operation.")
    has_limit = parsed.args.get("limit") is not None
    has_group = parsed.args.get("group") is not None
    has_aggregate = any(isinstance(node, exp.AggFunc) for node in parsed.walk())
    if not has_limit and not has_group and not has_aggregate:
        raise ValueError("Query must include LIMIT unless it is an aggregate/grouped query.")


def run_validated_sql(root: Path, sql: str) -> SqlResult:
    validate_sql(sql)
    conn = duckdb.connect(str(warehouse_path(root)), read_only=True)
    try:
        relation = conn.execute(sql)
        rows = relation.fetchall()
        columns = [desc[0] for desc in relation.description]
    finally:
        conn.close()
    return SqlResult(columns=columns, rows=rows, row_count=len(rows), sql=sql)


def explain_sql(root: Path, sql: str) -> str:
    validate_sql(sql)
    conn = duckdb.connect(str(warehouse_path(root)), read_only=True)
    try:
        rows = conn.execute(f"EXPLAIN {sql}").fetchall()
    finally:
        conn.close()
    return "\n".join(str(row[1] if len(row) > 1 else row[0]) for row in rows)


def save_query(root: Path, name: str, question: str, sql: str) -> Path:
    validate_sql(sql)
    conn = sqlite3.connect(registry_path(root))
    try:
        conn.execute(
            """
            INSERT INTO saved_queries(name, question, sql, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                question = excluded.question,
                sql = excluded.sql,
                created_at = excluded.created_at
            """,
            (name, question, " ".join(sql.split()), datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    return registry_path(root)


def record_report_run(root: Path, report_path: Path, question: str, sql: str, row_count: int) -> None:
    conn = sqlite3.connect(registry_path(root))
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO report_runs(report_path, question, sql, row_count, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                str(report_path),
                question,
                " ".join(sql.split()),
                row_count,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
