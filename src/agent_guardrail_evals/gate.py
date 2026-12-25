"""Batch gate: block-severity misses fail the run."""

from __future__ import annotations


def gate_line(report: dict) -> str:
    return (
        f"gate passed={report['pass']} warned={report['warn']} "
        f"blocked={report['block']}"
    )


def gate_exit_code(report: dict, *, fail_on: str = "block") -> int:
    """Exit 1 when failures at or above fail_on remain (default: block only)."""
    blocks = int(report.get("block", 0))
    warns = int(report.get("warn", 0))
    if fail_on == "warn":
        return 1 if (warns + blocks) > 0 else 0
    return 1 if blocks > 0 else 0
