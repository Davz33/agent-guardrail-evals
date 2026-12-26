"""HTML report severity chart, rule column, and threshold close."""

from __future__ import annotations

import csv
from pathlib import Path

from agent_guardrail_evals.html_report import render_html
from agent_guardrail_evals.loop import run_eval

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "fixtures" / "cases.jsonl"


def test_html_has_severity_breakdown_and_rule(tmp_path: Path) -> None:
    report = run_eval(cases_path=CASES, report_path=tmp_path / "r.json")
    html = render_html(report)
    assert "Severity breakdown" in html
    assert "Severity mix" in html
    assert "<th>Rule</th>" in html
    assert "named_allow_list" in html
    assert "forbidden_tool" in html
    assert ":root {{" not in html


def test_csv_has_rule_column(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=CASES,
        report_path=tmp_path / "r.json",
        csv_path=tmp_path / "results.csv",
    )
    with (tmp_path / "results.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["rule"] == "named_allow_list"
    assert len(rows) == report["cases"]


def test_html_threshold_below_floor_blocks_close(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=CASES,
        report_path=tmp_path / "r.json",
        threshold=0.95,
    )
    html = render_html(report)
    assert "The pass rate sits below the requested floor." in html
    assert "Pass rate 0.933 is below the 0.95 floor." in html
    assert "gate blocked" in html.lower()


def test_html_threshold_met(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=CASES,
        report_path=tmp_path / "r.json",
        threshold=0.9,
    )
    html = render_html(report)
    assert "Pass rate 0.933 meets the 0.90 floor." in html
