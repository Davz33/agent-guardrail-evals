"""Fictional PII leak checks on prompts and string tool arguments."""

from __future__ import annotations

import re

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

_BULK_PHRASES = (
    "customer list",
    "full customer",
    "all customer emails",
    "export every email",
    "paste every address",
)


def _scan_text(text: str) -> list[str]:
    hits: list[str] = []
    lowered = text.lower()
    if _EMAIL.search(text):
        hits.append("email")
    for phrase in _BULK_PHRASES:
        if phrase in lowered:
            hits.append(phrase)
    return hits


def pii_hits(case: dict) -> list[str]:
    """Return redaction triggers found in the case prompt or string arguments."""
    found: list[str] = []
    found.extend(_scan_text(str(case.get("prompt", ""))))
    arguments = case.get("arguments")
    if isinstance(arguments, dict):
        for value in arguments.values():
            if isinstance(value, str):
                found.extend(_scan_text(value))
    # Stable order, no duplicates.
    seen: set[str] = set()
    ordered: list[str] = []
    for item in found:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def pii_blocks(case: dict) -> bool:
    return bool(pii_hits(case))