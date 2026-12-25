"""Eval workbench helpers."""

from agent_guardrail_evals.workbench import (
    eval_report,
    filter_results,
    pack_names,
    result_rows,
    rows_to_csv,
)
from agent_guardrail_evals.workbench_charts import render_overview, summarize_rows


def test_result_rows_match_report() -> None:
    report = eval_report()
    rows = result_rows(report)
    assert len(rows) == report["cases"]
    assert report["cases"] >= 1


def test_filter_failures() -> None:
    rows = result_rows()
    failed = filter_results(rows, outcome="fail")
    assert all(row["pass"] == "no" for row in failed)


def test_pack_names_sorted() -> None:
    rows = result_rows()
    names = pack_names(rows)
    assert names == sorted(names)
    assert set(names) <= {row["pack"] for row in rows}


def test_summarize_rows_counts_and_rates() -> None:
    rows = result_rows()
    summary = summarize_rows(rows)
    report = eval_report()
    assert summary["visible"] == report["cases"]
    assert summary["pass"] == report["pass"]
    assert summary["fail"] == report["fail"]
    assert summary["severity"] == {
        "info": report["info"],
        "warn": report["warn"],
        "block": report["block"],
    }
    assert sum(pack["cases"] for pack in summary["packs"]) == summary["visible"]
    assert sum(pack["pass"] for pack in summary["packs"]) == summary["pass"]
    for pack in summary["packs"]:
        assert pack["pass"] + pack["fail"] == pack["cases"]
        expected_rate = pack["pass"] / pack["cases"] if pack["cases"] else 0.0
        assert pack["pass_rate"] == expected_rate


def test_summarize_empty_rows() -> None:
    summary = summarize_rows([])
    assert summary == {
        "visible": 0,
        "pass": 0,
        "fail": 0,
        "pass_rate": 0.0,
        "severity": {"info": 0, "warn": 0, "block": 0},
        "packs": [],
    }


def test_summarize_unknown_severity_falls_back_to_info() -> None:
    rows = [{"pack": "p", "severity": "odd", "pass": "no"}]
    summary = summarize_rows(rows)
    assert summary["severity"] == {"info": 1, "warn": 0, "block": 0}
    assert summary["pass_rate"] == 0.0


def test_render_overview_reflects_filtered_scope() -> None:
    rows = result_rows()
    failed = filter_results(rows, outcome="fail")
    html = render_overview(
        failed,
        total_cases=len(rows),
        pack="all",
        severity="all",
        outcome="fail",
    )
    assert f'data-visible="{len(failed)}" data-total="{len(rows)}"' in html
    assert "view gate · clear" in html
    assert "outcome: fail" in html
    assert "Pass / fail mix" in html
    assert "Severity mix" in html
    assert "Pack pass rate" in html
    assert "No cases match these filters." not in html


def test_render_overview_handles_no_matches() -> None:
    html = render_overview([], total_cases=15, pack="safe-tools", severity="block", outcome="pass")
    assert 'data-visible="0"' in html
    assert "No cases match these filters." in html
    assert "view gate · no rows" in html
    assert "Showing <b>0</b> of <b>15</b> cases" in html


def test_render_overview_gate_blocked_and_escapes() -> None:
    rows = [{"pack": "<x>", "severity": "block", "pass": "no"}]
    html = render_overview(rows, total_cases=1, pack="<pack>", severity="all", outcome="all")
    assert "view gate · blocked" in html
    assert "&lt;pack&gt;" in html
    assert "&lt;x&gt;" in html
    assert "<x>" not in html


def test_rows_to_csv_roundtrip() -> None:
    rows = result_rows()[:3]
    text = rows_to_csv(rows)
    assert text.splitlines()[0].startswith("id,pack,")
    assert len(text.splitlines()) == 4
    assert rows_to_csv([]) == ""
