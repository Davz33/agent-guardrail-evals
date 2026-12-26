"""Write eval results as CSV or JUnit XML for CI dashboards."""

from __future__ import annotations

import csv
import html
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring


def write_csv(report: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "pack",
        "expected",
        "decision",
        "pass",
        "severity",
        "pii_hits",
        "drift",
        "rule",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in report.get("results") or []:
            hits = row.get("pii_hits") or []
            writer.writerow(
                {
                    "id": row.get("id", ""),
                    "pack": row.get("pack", ""),
                    "expected": row.get("expected", ""),
                    "decision": row.get("decision", ""),
                    "pass": row.get("pass"),
                    "severity": row.get("severity", ""),
                    "pii_hits": "|".join(str(item) for item in hits),
                    "drift": row.get("drift"),
                    "rule": row.get("rule", ""),
                }
            )
    return path


def write_junit(report: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    results = report.get("results") or []
    failures = sum(1 for row in results if not row.get("pass"))
    suite = Element(
        "testsuite",
        {
            "name": "guardrail-evals",
            "tests": str(len(results)),
            "failures": str(failures),
        },
    )
    for row in results:
        case = SubElement(
            suite,
            "testcase",
            {
                "classname": str(row.get("pack", "unassigned")),
                "name": str(row.get("id", "")),
            },
        )
        if not row.get("pass"):
            failure = SubElement(case, "failure")
            message = (
                f"expected={row.get('expected')} got={row.get('decision')} "
                f"severity={row.get('severity')}"
            )
            failure.set("message", message)
            failure.text = html.escape(message)
    path.write_bytes(
        b'<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(suite, encoding="utf-8")
    )
    return path