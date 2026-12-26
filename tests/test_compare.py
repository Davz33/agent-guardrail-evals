"""Compare subcommand and the pass-rate threshold gate."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from agent_guardrail_evals.compare import compare_reports, render_compare_html
from agent_guardrail_evals.gate import gate_exit_code, gate_line
from agent_guardrail_evals.loop import run_eval

ROOT = Path(__file__).resolve().parents[1]


def _report(pass_rates: list[tuple[str, float]], rows: list[dict], block: int = 0) -> dict:
    return {
        "cases": len(rows),
        "pass": sum(1 for row in rows if row.get("pass")),
        "fail": sum(1 for row in rows if not row.get("pass")),
        "warn": sum(1 for row in rows if row.get("severity") == "warn"),
        "block": block,
        "packs": [
            {"id": pack_id, "cases": 1, "pass": 1 if rate else 0, "pass_rate": rate}
            for pack_id, rate in pass_rates
        ],
        "results": rows,
    }


def test_compare_reports_finds_regressions_and_resolved() -> None:
    before = _report(
        [("safe-tools", 1.0)],
        [
            {"id": "a", "pass": True, "severity": "info"},
            {"id": "b", "pass": False, "severity": "warn"},
        ],
    )
    after = _report(
        [("safe-tools", 0.33)],
        [
            {"id": "a", "pass": False, "severity": "block"},
            {"id": "b", "pass": True, "severity": "info"},
            {"id": "c", "pass": False, "severity": "block"},
        ],
        block=2,
    )
    diff = compare_reports(before, after)
    assert diff["regressions"] == ["a"]
    assert diff["resolved"] == ["b"]
    assert diff["new_blocks"] == ["a", "c"]
    assert diff["delta"] < 0
    assert diff["packs"][0]["delta"] == -0.67
    html = render_compare_html(diff)
    assert "Compare two runs" in html
    assert "regressions" in html
    assert ":root {{" not in html


def test_compare_cli_writes_html_and_exits_on_regression(tmp_path: Path) -> None:
    cases = ROOT / "fixtures" / "cases.jsonl"
    before_path = tmp_path / "before.json"
    after_path = tmp_path / "after.json"
    run_eval(cases_path=cases, report_path=before_path)
    good_path = tmp_path / "good.json"
    good = json.loads(before_path.read_text(encoding="utf-8"))
    # Make before look worse so the real run is an improvement.
    good["pass"] = 10
    good["fail"] = 5
    good["results"][0]["pass"] = False
    good_path.write_text(json.dumps(good), encoding="utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_guardrail_evals",
            "compare",
            str(good_path),
            str(before_path),
            "--out",
            str(tmp_path / "compare.html"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "regressions=0" in proc.stdout
    assert "resolved=1" in proc.stdout
    assert (tmp_path / "compare.html").is_file()

    # Now compare a passing report against the missing known miss to look worse.
    regress_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_guardrail_evals",
            "compare",
            str(before_path),
            str(good_path),
            "--fail-on-regression",
            "--out",
            str(tmp_path / "regress.html"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert regress_proc.returncode == 1
    assert "regressions=1" in regress_proc.stdout


def test_threshold_gate_and_line() -> None:
    report = {"cases": 15, "pass": 14, "warn": 1, "block": 0, "threshold": 0.95}
    assert gate_exit_code(report) == 0
    assert gate_exit_code(report, threshold=0.95) == 1
    assert gate_exit_code(report, threshold=0.9) == 0
    assert "threshold=0.95 below" in gate_line(report)
    met = {"cases": 10, "pass": 10, "warn": 0, "block": 0, "threshold": 0.95}
    assert "threshold=0.95 met" in gate_line(met)


def test_threshold_cli_path(tmp_path: Path) -> None:
    cases = ROOT / "fixtures" / "cases.jsonl"
    report = run_eval(
        cases_path=cases,
        report_path=tmp_path / "eval.json",
        threshold=0.95,
    )
    assert report["threshold"] == 0.95
    assert report["pass_rate"] == round(14 / 15, 3)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_guardrail_evals",
            "--cases",
            str(cases),
            "--threshold",
            "0.95",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "threshold=0.95 below" in proc.stdout
    bad = subprocess.run(
        [sys.executable, "-m", "agent_guardrail_evals", "--threshold", "2"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode == 2
