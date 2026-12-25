"""Eval HTML opens with a gate close."""

from pathlib import Path

from agent_guardrail_evals.html_report import render_html
from agent_guardrail_evals.loop import run_eval
from agent_guardrail_evals.loop import repo_root


def test_eval_html_has_gate_close(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=repo_root() / "fixtures" / "cases.jsonl",
        report_path=tmp_path / "eval-report.json",
    )
    html = render_html(report)
    assert "Gate close" in html
    assert "warn-unknown-tool" in html
    assert html.find("Gate close") < html.find("Packs")
    assert ":root {{" not in html
