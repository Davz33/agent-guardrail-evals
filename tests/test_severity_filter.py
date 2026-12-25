"""CLI severity filter trims the results list in the written report."""

from __future__ import annotations

from pathlib import Path

from agent_guardrail_evals.loop import run_eval

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "fixtures" / "cases.jsonl"


def test_min_severity_warn_keeps_top_counts(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=CASES,
        report_path=tmp_path / "eval-report.json",
        min_severity="warn",
    )
    assert report["cases"] == 15
    assert report["warn"] == 1
    assert report["severity_filter"] == "warn"
    assert len(report["results"]) == 1
    assert report["results"][0]["severity"] == "warn"