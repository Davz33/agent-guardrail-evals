"""Compile the C++ eval and check the golden fixture counts."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "cpp" / "src" / "main.cpp"
BINARY = ROOT / "cpp" / "build" / "guardrail_eval"
CASES = ROOT / "fixtures" / "cases.jsonl"


def _compiler() -> str | None:
    return shutil.which("c++") or shutil.which("clang++") or shutil.which("g++")


@pytest.fixture(scope="module")
def cpp_bin() -> Path:
    compiler = _compiler()
    if compiler is None:
        pytest.skip("no C++ compiler")
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    built = subprocess.run(
        [compiler, "-O2", "-std=c++17", "-o", str(BINARY), str(SRC)],
        capture_output=True,
        text=True,
    )
    assert built.returncode == 0, built.stderr
    return BINARY


def test_cpp_golden_counts(cpp_bin: Path) -> None:
    proc = subprocess.run(
        [str(cpp_bin), str(CASES), "--counts"],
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


def test_cpp_fail_on_warn(cpp_bin: Path) -> None:
    proc = subprocess.run(
        [str(cpp_bin), str(CASES), "--fail-on", "warn"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1


def test_cpp_summary_and_gate(cpp_bin: Path) -> None:
    proc = subprocess.run(
        [str(cpp_bin), str(CASES)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "cases=15 pass=14 fail=1 allow=3 refuse=12" in proc.stdout
    assert "severity info=14 warn=1 block=0" in proc.stdout
    assert "replay drift=0" in proc.stdout
    assert "gate passed=14 warned=1 blocked=0" in proc.stdout
