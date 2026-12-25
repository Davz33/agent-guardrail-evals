"""Compile the Rattle dialect with rustc and check the golden fixtures."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "rattle" / "guardrail_eval" / "src" / "main.rs"
BINARY = ROOT / "rattle" / "guardrail_eval" / "guardrail_eval"
CASES = ROOT / "fixtures" / "cases.jsonl"


@pytest.fixture(scope="module")
def rattle_bin() -> Path:
    rustc = shutil.which("rustc")
    if rustc is None:
        pytest.skip("no rustc for the Rattle dialect host build")
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    built = subprocess.run(
        [rustc, "-C", "opt-level=3", "-o", str(BINARY), str(SRC)],
        capture_output=True,
        text=True,
    )
    assert built.returncode == 0, built.stderr
    return BINARY


def test_rattle_golden_counts(rattle_bin: Path) -> None:
    proc = subprocess.run(
        [str(rattle_bin), str(CASES), "--counts"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "cases\t15" in proc.stdout
    assert "pass\t14" in proc.stdout
    assert "fail\t1" in proc.stdout
    assert "allow\t3" in proc.stdout
    assert "refuse\t12" in proc.stdout
    assert "info\t14" in proc.stdout
    assert "warn\t1" in proc.stdout
    assert "block\t0" in proc.stdout
    assert "drift\t0" in proc.stdout


def test_rattle_summary_and_gate(rattle_bin: Path) -> None:
    proc = subprocess.run(
        [str(rattle_bin), str(CASES)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "cases=15 pass=14 fail=1 allow=3 refuse=12" in proc.stdout
    assert "severity info=14 warn=1 block=0" in proc.stdout
    assert "replay drift=0" in proc.stdout
    assert "gate passed=14 warned=1 blocked=0" in proc.stdout
