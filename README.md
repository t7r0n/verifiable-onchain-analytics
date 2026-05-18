# Verifiable Onchain Analytics

A local analytics prototype for answering supported blockchain data questions with SQL provenance.

The project builds a deterministic synthetic DuckDB warehouse, plans a small set of analyst questions, executes validated read-only SQL, and writes machine-checkable report artifacts. It is intentionally offline by default: no provider key, RPC endpoint, hosted warehouse, or external API is required.

## Design intent

Local verifiable onchain intelligence agent prototype with SQL provenance.

## Implementation notes

- Synthetic local warehouse with common onchain tables
- Schema search and table description commands
- Read-only SQL validation with table allow-listing
- Explain-plan capture and row-count metadata
- Numeric claim verification against query results
- Saved-query registry in SQLite
- Reproducibility bundles and SVG charts
- JSONL stdio tool loop for local automation experiments

## Reproduce the run

```bash
uv sync
rm -rf fixtures questions outputs
uv run onchain-analytics init-demo
uv run onchain-analytics search-schema "stablecoin net flow chain"
uv run onchain-analytics ask "Which chain had the largest stablecoin outflow last week?"
uv run onchain-analytics verify outputs/reports/stablecoin_flow.json
uv run onchain-analytics benchmark
uv run onchain-analytics dashboard
uv run onchain-analytics export-demo-pack
```

## Artifacts

- `fixtures/warehouse.duckdb`
- `fixtures/schema_catalog.json`
- `fixtures/metadata.sqlite3`
- `outputs/reports/*.json`
- `outputs/charts/*.svg`
- `outputs/bundles/*.json`
- `outputs/sql_task_packet.md`

## Release checks

```bash
uv run ruff check .
uv run pytest -q
uv run onchain-analytics --help
```

## Public data stance

Every example in `verifiable-onchain-analytics` is fabricated for repeatability. Generated outputs are rebuildable artifacts, not source material.
