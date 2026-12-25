"""Policy packs report a pass rate for each group of rules."""

from __future__ import annotations

from pathlib import Path

from agent_guardrail_evals.loop import run_eval
from agent_guardrail_evals.packs import summarize_packs

ROOT = Path(__file__).resolve().parents[1]


def test_fixture_packs_have_rates(tmp_path: Path) -> None:
    report = run_eval(
        cases_path=ROOT / "fixtures" / "cases.jsonl",
        packs_path=ROOT / "fixtures" / "policy-packs.json",
        report_path=tmp_path / "eval-report.json",
    )
    by_id = {pack["id"]: pack for pack in report["packs"]}
    assert list(by_id) == [
        "safe-tools",
        "refuse-tools",
        "prompt-guards",
        "argument-schema",
    ]
    assert by_id["safe-tools"]["pass_rate"] == 0.75
    assert by_id["refuse-tools"]["pass_rate"] == 1.0
    assert by_id["prompt-guards"]["pass_rate"] == 1.0
    assert by_id["argument-schema"]["pass_rate"] == 1.0
    assert by_id["argument-schema"]["rules"] == [
        "required_keys",
        "typed_values",
        "unknown_arguments",
    ]


def test_unknown_pack_is_still_listed() -> None:
    summary = summarize_packs(
        [{"pack": "extra", "pass": True}],
        [{"id": "safe-tools", "rules": ["allowed_tool"]}],
    )
    assert [row["id"] for row in summary] == ["safe-tools", "extra"]
    assert summary[1]["pass_rate"] == 1.0
