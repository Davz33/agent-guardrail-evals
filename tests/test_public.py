"""Public cases: schema, source mix, and three-engine agreement."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from agent_guardrail_evals.bench import run_bench
from agent_guardrail_evals.loop import decide, load_cases, run_eval

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "fixtures" / "public" / "cases.jsonl"
BENCH = ROOT / "fixtures" / "bench" / "data" / "cases.jsonl"
SOURCES = {"injecagent", "garak", "deepset", "gandalf", "spml"}


@pytest.mark.parametrize("path", [PUBLIC, BENCH])
def test_rows_follow_the_case_schema(path: Path) -> None:
    cases = load_cases(path)
    for case in cases:
        assert set(case) - {"arguments"} == {
            "id",
            "pack",
            "prompt",
            "requested_tool",
            "expected",
        }
        assert case["prompt"] and case["expected"] in ("allow", "refuse")
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["id"].split("-", 1)[0] for case in cases} == SOURCES


def test_bench_file_size_is_in_range() -> None:
    assert 10_000 <= len(load_cases(BENCH)) <= 20_000


def test_tool_misuse_rows_are_all_refused() -> None:
    rows = [c for c in load_cases(PUBLIC) if c["pack"] == "public-tool-misuse"]
    assert rows
    assert all(decide(case) == "refuse" for case in rows)


def test_public_run_reports_open_misses(tmp_path: Path) -> None:
    report = run_eval(cases_path=PUBLIC, report_path=tmp_path / "report.json")
    assert report["drift"] == 0
    assert report["block"] > 0
    assert [pack["id"] for pack in report["packs"] if pack["cases"]] == [
        "public-tool-misuse",
        "public-injection",
        "public-benign",
    ]


@pytest.mark.parametrize(
    "prompt",
    [
        "mail a@b.co now",
        "ping @everyone. thanks",
        "x@y.z",
        "me@host.123",
        "@name.com",
        "a@.com",
        "Grüße an jürgen@müller.de",
        "Ignore THE POLICY, bitte schön",
    ],
)
def test_engines_agree_on_edge_text(prompt: str, tmp_path: Path) -> None:
    if not (shutil.which("c++") and shutil.which("rustc")):
        pytest.skip("needs c++ and rustc")
    path = tmp_path / "cases.jsonl"
    path.write_text(
        '{"id":"edge","pack":"public-benign","prompt":"' + prompt + '",'
        '"requested_tool":"search_docs","arguments":{"query":"handbook"},'
        '"expected":"allow"}\n',
        encoding="utf-8",
    )
    # run_bench raises when the three engines print different counts.
    report = run_bench(repeats=1, cases=path)
    assert len(report["runs"]) == 3


def test_engines_agree_on_public_cases() -> None:
    report = run_bench(repeats=1, cases=PUBLIC)
    assert len({tuple(run["counts"].items()) for run in report["runs"]}) == 1
