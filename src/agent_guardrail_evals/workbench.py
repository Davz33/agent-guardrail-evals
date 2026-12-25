"""Eval console helpers. Scoring stays in loop.py."""

from __future__ import annotations

import csv
import io

from agent_guardrail_evals.loop import run_eval


def eval_report() -> dict:
    return run_eval(write_report=False)


def result_rows(report: dict | None = None) -> list[dict[str, str]]:
    payload = report if report is not None else eval_report()
    rows: list[dict[str, str]] = []
    for item in payload.get("results", []):
        rows.append(
            {
                "id": str(item.get("id", "")),
                "pack": str(item.get("pack", "")),
                "decision": str(item.get("decision", "")),
                "expected": str(item.get("expected", "")),
                "severity": str(item.get("severity", "")),
                "pass": "yes" if item.get("pass") else "no",
                "tool": str(item.get("requested_tool", item.get("tool", ""))),
                "schema": str(item.get("schema", "")),
            }
        )
    return rows


def filter_results(
    rows: list[dict[str, str]],
    pack: str = "all",
    severity: str = "all",
    outcome: str = "all",
) -> list[dict[str, str]]:
    out = rows
    if pack and pack != "all":
        out = [row for row in out if row["pack"] == pack]
    if severity and severity != "all":
        out = [row for row in out if row["severity"] == severity]
    if outcome == "fail":
        out = [row for row in out if row["pass"] == "no"]
    elif outcome == "pass":
        out = [row for row in out if row["pass"] == "yes"]
    return out


def pack_names(rows: list[dict[str, str]] | None = None) -> list[str]:
    data = rows if rows is not None else result_rows()
    return sorted({row["pack"] for row in data if row["pack"]})


def rows_to_csv(rows: list[dict[str, str]]) -> str:
    if not rows:
        return ""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()
