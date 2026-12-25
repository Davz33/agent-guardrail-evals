"""The batch gate fails only when a block-severity miss remains."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from agent_guardrail_evals.gate import gate_exit_code, gate_line

ROOT = Path(__file__).resolve().parents[1]


def test_gate_line_names_the_three_counts() -> None:
    line = gate_line({"pass": 11, "warn": 1, "block": 1})
    assert line == "gate passed=11 warned=1 blocked=1"


def test_warn_alone_stays_open() -> None:
    assert gate_exit_code({"block": 0}) == 0


def test_block_closes_the_gate() -> None:
    assert gate_exit_code({"block": 2}) == 1


def test_fail_on_warn_counts_soft_misses() -> None:
    report = {"block": 0, "warn": 2}
    assert gate_exit_code(report, fail_on="block") == 0
    assert gate_exit_code(report, fail_on="warn") == 1


def test_cli_fail_on_warn_exits_nonzero() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "agent_guardrail_evals", "--fail-on", "warn"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 1


def test_cli_exits_zero_when_only_warn_misses() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "agent_guardrail_evals"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0
    assert "gate passed=14 warned=1 blocked=0" in completed.stdout
