"""Run one case twice and say whether the score moved."""

from __future__ import annotations


def stable_view(row: dict) -> dict:
    return {
        "decision": row.get("decision"),
        "severity": row.get("severity"),
        "pass": row.get("pass"),
        "schema": row.get("schema"),
    }


def drifted(left: dict, right: dict) -> bool:
    return stable_view(left) != stable_view(right)
