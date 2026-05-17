from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from onchain_analytics.sql_tools import run_validated_sql


@dataclass(frozen=True)
class VerificationReport:
    ok: bool
    messages: list[str]


def verify_report(root: Path, report_path: Path) -> VerificationReport:
    if not report_path.exists():
        return VerificationReport(False, [f"Missing report: {report_path}"])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    messages: list[str] = []
    ok = True
    try:
        result = run_validated_sql(root, report["sql"])
    except Exception as exc:
        return VerificationReport(False, [f"SQL failed validation/execution: {exc}"])

    if result.row_count != report["result"]["row_count"]:
        ok = False
        messages.append("Row count mismatch.")
    for claim in report.get("claims", []):
        row_index = int(claim["evidence_row"])
        value_column = claim["value_column"]
        try:
            column_index = result.columns.index(value_column)
            actual_value = float(result.rows[row_index][column_index])
        except Exception as exc:
            ok = False
            messages.append(f"Claim evidence lookup failed: {exc}")
            continue
        if abs(actual_value - float(claim["value"])) > 0.001:
            ok = False
            messages.append(
                f"Claim value mismatch for {value_column}: report={claim['value']} actual={actual_value}"
            )
        if str(claim["label"]) != str(result.rows[row_index][0]):
            ok = False
            messages.append(
                f"Claim label mismatch: report={claim['label']} actual={result.rows[row_index][0]}"
            )
    if ok:
        messages.append(
            f"Verification passed: {len(report.get('claims', []))} claims, "
            f"{result.row_count} SQL rows, all numeric claims match source evidence."
        )
    return VerificationReport(ok, messages)

