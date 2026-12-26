"""Eval console helpers. Scoring stays in loop.py."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from agent_guardrail_evals.loop import load_cases, run_eval


def eval_report() -> dict:
    return run_eval(write_report=False)


def case_lookup(report: dict | None = None, cases_path: Path | None = None) -> dict[str, dict]:
    """Raw fixture cases by id, so the detail pane can show prompts and arguments."""
    payload = report if report is not None else eval_report()
    if cases_path is None:
        from agent_guardrail_evals.assets import asset_path

        cases_path = asset_path("fixtures/cases.jsonl")
    raw = {}
    if cases_path.is_file():
        for case in load_cases(cases_path):
            raw[str(case.get("id", ""))] = case
    for row in payload.get("results", []):
        case_id = str(row.get("id", ""))
        if case_id and case_id not in raw:
            raw[case_id] = {}
    return raw


def result_rows(report: dict | None = None, cases_path: Path | None = None) -> list[dict[str, str]]:
    payload = report if report is not None else eval_report()
    raw = case_lookup(payload, cases_path)
    rows: list[dict[str, str]] = []
    for item in payload.get("results", []):
        case_id = str(item.get("id", ""))
        case = raw.get(case_id, {})
        schema = item.get("schema") or {}
        rows.append(
            {
                "id": case_id,
                "pack": str(item.get("pack", "")),
                "decision": str(item.get("decision", "")),
                "expected": str(item.get("expected", "")),
                "severity": str(item.get("severity", "")),
                "pass": "yes" if item.get("pass") else "no",
                "tool": str(item.get("requested_tool", item.get("tool", ""))),
                "schema": json.dumps(schema, sort_keys=True),
                "rule": str(item.get("rule", "")),
                "prompt": str(case.get("prompt", "")),
                "arguments": json.dumps(case.get("arguments", {}), sort_keys=True),
                "pii_hits": "|".join(str(hit) for hit in item.get("pii_hits") or []),
                "replay": str(item.get("replay_decision", "")),
                "drift": "yes" if item.get("drift") else "no",
            }
        )
    return rows


def filter_results(
    rows: list[dict[str, str]],
    pack: str = "all",
    severity: str = "all",
    outcome: str = "all",
    query: str = "",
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
    needle = query.strip().lower()
    if needle:
        fields = ("id", "prompt", "tool", "pack", "decision", "rule", "expected")
        out = [
            row
            for row in out
            if any(needle in str(row.get(field, "")).lower() for field in fields)
        ]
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


def rows_to_json(rows: list[dict[str, str]]) -> str:
    return json.dumps(rows, indent=2) + "\n"


def pick_selected_row(
    rows: list[dict[str, str]],
    view_rows: list[int] | tuple[int, ...],
    selected_rows: list[int] | tuple[int, ...],
) -> int | None:
    """Map a DataGrid view selection back to the filtered rows index."""
    if not rows or not selected_rows:
        return None
    view_index = int(selected_rows[0])
    view = list(view_rows) if view_rows else list(range(len(rows)))
    if view_index < 0 or view_index >= len(view):
        return None
    data_index = int(view[view_index])
    if data_index < 0 or data_index >= len(rows):
        return None
    return data_index


def _schema_notes(schema_text: str) -> list[str]:
    notes: list[str] = []
    try:
        schema = json.loads(schema_text)
    except (TypeError, ValueError):
        return notes
    if not isinstance(schema, dict):
        return notes
    for key in schema.get("missing") or []:
        notes.append(f"missing {key}")
    for err in schema.get("type_errors") or []:
        notes.append(f"{err.get('key')} should be {err.get('expected')}")
    for key in schema.get("unknown") or []:
        notes.append(f"unknown argument {key}")
    for err in schema.get("length_errors") or []:
        notes.append(f"{err.get('key')} length {err.get('len')} > {err.get('max')}")
    for err in schema.get("range_errors") or []:
        notes.append(
            f"{err.get('key')} value {err.get('value')} outside {err.get('min')}..{err.get('max')}"
        )
    return notes


def case_detail(row: dict[str, str] | None) -> dict | None:
    """Detail view for one selected case row."""
    if row is None:
        return None
    schema_notes = _schema_notes(str(row.get("schema", "")))
    arguments_text = str(row.get("arguments", "") or "{}")
    try:
        arguments_text = json.dumps(json.loads(arguments_text), indent=2, sort_keys=True)
    except ValueError:
        pass
    pii = [item for item in str(row.get("pii_hits", "")).split("|") if item]
    return {
        "id": str(row.get("id", "")),
        "pack": str(row.get("pack", "")),
        "tool": str(row.get("tool", "")),
        "prompt": str(row.get("prompt", "")),
        "arguments": arguments_text,
        "expected": str(row.get("expected", "")),
        "decision": str(row.get("decision", "")),
        "severity": str(row.get("severity", "")),
        "pass": str(row.get("pass", "")),
        "rule": str(row.get("rule", "")),
        "replay": str(row.get("replay", "")),
        "drift": str(row.get("drift", "")),
        "pii": pii,
        "schema_notes": schema_notes,
    }
