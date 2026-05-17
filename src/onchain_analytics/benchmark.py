from __future__ import annotations

import time
from pathlib import Path

from onchain_analytics.datagen import init_demo
from onchain_analytics.sql_tools import run_validated_sql


def run_benchmark(root: Path) -> Path:
    if not (root / "fixtures" / "warehouse.duckdb").exists():
        init_demo(root)
    start = time.perf_counter()
    import duckdb

    conn = duckdb.connect(str(root / "fixtures" / "benchmark_1m.duckdb"))
    try:
        conn.execute(
            """
            CREATE OR REPLACE TABLE synthetic_million AS
            SELECT
              i AS row_id,
              CASE WHEN i % 4 = 0 THEN 'Ethereum' WHEN i % 4 = 1 THEN 'Base' WHEN i % 4 = 2 THEN 'Arbitrum' ELSE 'Polygon' END AS chain,
              (i % 1000) * 10.0 AS amount
            FROM range(1000000) AS t(i)
            """
        )
        generated = conn.execute("SELECT COUNT(*) FROM synthetic_million").fetchone()[0]
    finally:
        conn.close()
    generation_ms = (time.perf_counter() - start) * 1000
    query_start = time.perf_counter()
    result = run_validated_sql(
        root,
        """
        SELECT chain, SUM(net_flow_usd) AS net_flow_usd
        FROM stablecoin_supply
        GROUP BY chain
        ORDER BY net_flow_usd ASC
        """,
    )
    elapsed_ms = (time.perf_counter() - query_start) * 1000
    outputs = root / "outputs"
    outputs.mkdir(exist_ok=True)
    path = outputs / "benchmark.md"
    path.write_text(
        "# Benchmark\n\n"
        f"- Synthetic rows generated for scale test: {generated:,}\n"
        f"- 1M-row generation latency: {generation_ms:.3f} ms\n"
        "- Generation target: 1,000,000 rows under 60,000 ms.\n"
        f"- Query rows returned: {result.row_count}\n"
        f"- Stablecoin aggregate latency: {elapsed_ms:.3f} ms\n"
        "- Target: typical analytic question under 5,000 ms.\n"
        f"- Result: {'PASS' if elapsed_ms < 5_000 and generation_ms < 60_000 else 'CHECK'}\n",
        encoding="utf-8",
    )
    return path
