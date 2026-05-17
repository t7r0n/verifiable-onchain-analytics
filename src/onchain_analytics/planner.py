from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlannedQuestion:
    slug: str
    question: str
    sql: str
    chart_title: str
    answer_template: str
    value_column: str


def plan_question(question: str) -> PlannedQuestion:
    lowered = question.lower()
    if "bridge" in lowered:
        return PlannedQuestion(
            slug="bridge_risk",
            question=question,
            sql="""
                SELECT
                    source_chain || ' -> ' || destination_chain AS route,
                    SUM(net_flow_usd) AS net_flow_usd,
                    COUNT(*) AS days
                FROM bridge_flows
                WHERE flow_date >= DATE '2026-05-10'
                GROUP BY route
                ORDER BY net_flow_usd ASC
                LIMIT 5
            """,
            chart_title="Bridge outflow by route",
            answer_template="{label} had the largest abnormal bridge outflow at {value:,.0f} USD net flow.",
            value_column="net_flow_usd",
        )
    if "whale" in lowered or "wallet" in lowered:
        return PlannedQuestion(
            slug="whale_accumulation",
            question=question,
            sql="""
                SELECT
                    t.wallet,
                    COALESCE(w.label, 'unlabeled') AS label,
                    SUM(t.amount) AS accumulated_usdc
                FROM token_transfers t
                LEFT JOIN wallet_labels w ON w.wallet = t.wallet
                WHERE t.token = 'USDC' AND t.direction = 'in'
                GROUP BY t.wallet, label
                ORDER BY accumulated_usdc DESC
                LIMIT 5
            """,
            chart_title="Top USDC accumulation wallets",
            answer_template="{label} accumulated the most USDC at {value:,.0f}.",
            value_column="accumulated_usdc",
        )
    if "stablecoin" in lowered or "outflow" in lowered or "flow" in lowered:
        return PlannedQuestion(
            slug="stablecoin_flow",
            question=question,
            sql="""
                SELECT
                    chain,
                    SUM(net_flow_usd) AS net_flow_usd,
                    COUNT(*) AS days
                FROM stablecoin_supply
                WHERE token = 'USDC' AND sample_date >= DATE '2026-05-10'
                GROUP BY chain
                ORDER BY net_flow_usd ASC
                LIMIT 5
            """,
            chart_title="USDC net flow by chain",
            answer_template="{label} had the largest stablecoin outflow at {value:,.0f} USD net flow.",
            value_column="net_flow_usd",
        )
    raise ValueError(
        "Unsupported local question. Try stablecoin outflow, bridge risk, or whale accumulation."
    )

