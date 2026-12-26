"""Batch gate: block-severity misses fail the run."""

from __future__ import annotations


def gate_line(report: dict) -> str:
    line = (
        f"gate passed={report['pass']} warned={report['warn']} "
        f"blocked={report['block']}"
    )
    threshold = report.get("threshold")
    if threshold is not None:
        rate = int(report.get("pass", 0))
        cases = int(report.get("cases", 0))
        share = rate / cases if cases else 0.0
        state = "below" if share < float(threshold) else "met"
        line += f" threshold={float(threshold):.2f} {state}"
    return line


def pass_rate(report: dict) -> float:
    cases = int(report.get("cases", 0))
    return int(report.get("pass", 0)) / cases if cases else 0.0


def gate_exit_code(
    report: dict, *, fail_on: str = "block", threshold: float | None = None
) -> int:
    """Exit 1 when failures at or above fail_on remain (default: block only).

    A pass-rate threshold below the requested floor also closes the gate.
    """
    blocks = int(report.get("block", 0))
    warns = int(report.get("warn", 0))
    if threshold is not None and pass_rate(report) < float(threshold):
        return 1
    if fail_on == "warn":
        return 1 if (warns + blocks) > 0 else 0
    return 1 if blocks > 0 else 0
