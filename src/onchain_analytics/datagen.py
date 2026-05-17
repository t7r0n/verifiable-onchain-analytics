from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb


@dataclass(frozen=True)
class DemoPaths:
    warehouse: Path
    catalog: Path
    metadata: Path


def init_demo(root: Path) -> DemoPaths:
    fixtures = root / "fixtures"
    questions = root / "questions"
    outputs = root / "outputs"
    for path in (fixtures, questions, outputs / "reports", outputs / "charts", outputs / "bundles"):
        path.mkdir(parents=True, exist_ok=True)

    warehouse = fixtures / "warehouse.duckdb"
    if warehouse.exists():
        warehouse.unlink()
    conn = duckdb.connect(str(warehouse))
    _create_tables(conn)
    _insert_data(conn)
    conn.close()

    catalog = fixtures / "schema_catalog.json"
    catalog.write_text(json.dumps(_catalog(), indent=2), encoding="utf-8")
    metadata = fixtures / "metadata.json"
    metadata.write_text(
        json.dumps(
            {
                "dataset": "synthetic_onchain_demo",
                "generated_by": "onchain-analytics init-demo",
                "fresh_through": "2026-05-16",
                "planted_events": [
                    "Ethereum USDC outflow shock during last week",
                    "Arbitrum bridge outflow anomaly",
                    "Polygon DEX volume spike",
                    "wallet_007 whale accumulation",
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (questions / "stablecoin_flow.md").write_text(
        "Which chain had the largest stablecoin outflow last week?", encoding="utf-8"
    )
    (questions / "bridge_risk.md").write_text(
        "Which bridge route had the biggest abnormal outflow?", encoding="utf-8"
    )
    (questions / "whale_accumulation.md").write_text(
        "Which wallet accumulated the most USDC over the sample?", encoding="utf-8"
    )
    _init_registry(root)
    return DemoPaths(warehouse, catalog, metadata)


def _init_registry(root: Path) -> None:
    registry = root / "fixtures" / "metadata.sqlite3"
    if registry.exists():
        registry.unlink()
    conn = sqlite3.connect(registry)
    try:
        conn.executescript(
            """
            CREATE TABLE saved_queries (
                name TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                sql TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE report_runs (
                report_path TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                sql TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
    finally:
        conn.close()


def _create_tables(conn: duckdb.DuckDBPyConnection) -> None:
    conn.execute(
        """
        CREATE TABLE blocks(chain VARCHAR, block_date DATE, block_count INTEGER);
        CREATE TABLE transactions(chain VARCHAR, tx_date DATE, tx_count INTEGER, active_wallets INTEGER);
        CREATE TABLE token_transfers(
            chain VARCHAR, transfer_date DATE, token VARCHAR, wallet VARCHAR, amount DOUBLE, direction VARCHAR
        );
        CREATE TABLE dex_trades(chain VARCHAR, trade_date DATE, token_pair VARCHAR, volume_usd DOUBLE);
        CREATE TABLE stablecoin_supply(
            chain VARCHAR, sample_date DATE, token VARCHAR, supply_usd DOUBLE, net_flow_usd DOUBLE
        );
        CREATE TABLE wallet_labels(wallet VARCHAR, label VARCHAR, risk_tier VARCHAR);
        CREATE TABLE bridge_flows(
            source_chain VARCHAR, destination_chain VARCHAR, flow_date DATE, token VARCHAR, net_flow_usd DOUBLE
        );
        CREATE TABLE protocol_events(chain VARCHAR, event_date DATE, protocol VARCHAR, event_type VARCHAR, severity VARCHAR);
        CREATE TABLE prices(token VARCHAR, price_date DATE, price_usd DOUBLE);
        """
    )


def _insert_data(conn: duckdb.DuckDBPyConnection) -> None:
    start = date(2026, 3, 18)
    chains = ["Ethereum", "Base", "Arbitrum", "Polygon"]
    wallets = [f"wallet_{idx:03d}" for idx in range(1, 16)]
    for day_index in range(60):
        current = start + timedelta(days=day_index)
        for chain_index, chain in enumerate(chains):
            conn.execute("INSERT INTO blocks VALUES (?, ?, ?)", [chain, current, 7100 + chain_index * 900])
            conn.execute(
                "INSERT INTO transactions VALUES (?, ?, ?, ?)",
                [chain, current, 120_000 + day_index * 250 + chain_index * 6000, 18_000 + chain_index * 900],
            )
            base_flow = 2_000_000 + chain_index * 450_000 + day_index * 12_000
            if chain == "Ethereum" and day_index >= 53:
                base_flow = -14_000_000 - (day_index - 53) * 750_000
            conn.execute(
                "INSERT INTO stablecoin_supply VALUES (?, ?, 'USDC', ?, ?)",
                [chain, current, 800_000_000 + chain_index * 125_000_000 + day_index * 1_000_000, base_flow],
            )
            volume = 30_000_000 + chain_index * 4_000_000 + day_index * 100_000
            if chain == "Polygon" and day_index == 48:
                volume = 210_000_000
            conn.execute(
                "INSERT INTO dex_trades VALUES (?, ?, 'USDC/WETH', ?)",
                [chain, current, volume],
            )
            for wallet_index, wallet in enumerate(wallets[:4]):
                amount = 50_000 + wallet_index * 10_000 + day_index * 500
                if wallet == "wallet_007":
                    continue
                conn.execute(
                    "INSERT INTO token_transfers VALUES (?, ?, 'USDC', ?, ?, 'in')",
                    [chain, current, wallet, amount],
                )
        whale_amount = 1_250_000 + day_index * 25_000
        conn.execute(
            "INSERT INTO token_transfers VALUES ('Ethereum', ?, 'USDC', 'wallet_007', ?, 'in')",
            [current, whale_amount],
        )
        bridge_flow = 1_800_000 + day_index * 20_000
        if day_index >= 52:
            bridge_flow = -9_000_000 - (day_index - 52) * 600_000
        conn.execute(
            "INSERT INTO bridge_flows VALUES ('Arbitrum', 'Ethereum', ?, 'USDC', ?)",
            [current, bridge_flow],
        )
        conn.execute("INSERT INTO prices VALUES ('USDC', ?, 1.0)", [current])
    labels = [
        ("wallet_001", "market_maker", "low"),
        ("wallet_002", "exchange", "medium"),
        ("wallet_003", "treasury", "low"),
        ("wallet_004", "fund", "medium"),
        ("wallet_007", "whale_accumulator", "high"),
    ]
    conn.executemany("INSERT INTO wallet_labels VALUES (?, ?, ?)", labels)
    conn.execute(
        "INSERT INTO protocol_events VALUES ('Ethereum', DATE '2026-05-12', 'stablecoin_router', 'outflow_watch', 'high')"
    )


def _catalog() -> list[dict[str, object]]:
    return [
        {
            "table": "stablecoin_supply",
            "description": "Daily stablecoin supply and net flow by chain and token.",
            "columns": ["chain", "sample_date", "token", "supply_usd", "net_flow_usd"],
        },
        {
            "table": "bridge_flows",
            "description": "Daily bridge net flows by source and destination chain.",
            "columns": ["source_chain", "destination_chain", "flow_date", "token", "net_flow_usd"],
        },
        {
            "table": "token_transfers",
            "description": "Wallet-level token transfer amounts and directions.",
            "columns": ["chain", "transfer_date", "token", "wallet", "amount", "direction"],
        },
        {
            "table": "dex_trades",
            "description": "Daily DEX volume by chain and token pair.",
            "columns": ["chain", "trade_date", "token_pair", "volume_usd"],
        },
        {
            "table": "wallet_labels",
            "description": "Local wallet labels and risk tiers.",
            "columns": ["wallet", "label", "risk_tier"],
        },
        {
            "table": "blocks",
            "description": "Daily block counts by chain.",
            "columns": ["chain", "block_date", "block_count"],
        },
        {
            "table": "transactions",
            "description": "Daily transaction and active wallet counts by chain.",
            "columns": ["chain", "tx_date", "tx_count", "active_wallets"],
        },
        {
            "table": "protocol_events",
            "description": "Protocol events that may explain anomalies.",
            "columns": ["chain", "event_date", "protocol", "event_type", "severity"],
        },
        {
            "table": "prices",
            "description": "Daily token prices.",
            "columns": ["token", "price_date", "price_usd"],
        },
    ]
