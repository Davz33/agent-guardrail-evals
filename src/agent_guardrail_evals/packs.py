"""Group scored cases by a policy pack and compute a pass rate."""

from __future__ import annotations

import json
from pathlib import Path


def load_packs(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    packs = data.get("packs", [])
    return [pack for pack in packs if isinstance(pack, dict) and pack.get("id")]


def summarize_packs(results: list[dict], packs: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for row in results:
        grouped.setdefault(str(row.get("pack", "unassigned")), []).append(row)
    order = [
        str(pack["id"])
        for pack in packs
        if str(pack["id"]) in grouped or not pack.get("optional")
    ]
    for pack_id in grouped:
        if pack_id not in order:
            order.append(pack_id)
    summary = []
    for pack_id in order:
        rows = grouped.get(pack_id, [])
        total = len(rows)
        passed = sum(1 for row in rows if row.get("pass"))
        rate = 0.0 if total == 0 else round(passed / total, 3)
        rules = []
        for pack in packs:
            if str(pack["id"]) == pack_id:
                rules = list(pack.get("rules", []))
                break
        summary.append(
            {
                "id": pack_id,
                "rules": rules,
                "cases": total,
                "pass": passed,
                "pass_rate": rate,
            }
        )
    return summary
