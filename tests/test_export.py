"""CSV and JUnit export from eval reports."""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
from pathlib import Path

from agent_guardrail_evals.export import write_csv, write_junit
from agent_guardrail_evals.loop import run_eval

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "fixtures" / "cases.jsonl"


def test_csv_and_junit_round_trip(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=CASES,
        report_path=tmp_path / "eval-report.json",
        csv_path=tmp_path / "results.csv",
        junit_path=tmp_path / "results.xml",
    )
    with (tmp_path / "results.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == report["cases"]
    assert rows[0]["id"]
    tree = ET.parse(tmp_path / "results.xml")
    suite = tree.getroot()
    assert suite.attrib["tests"] == str(report["cases"])
    assert int(suite.attrib["failures"]) == report["fail"]