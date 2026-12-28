"""DataGrid presentation for the workbench case table: order, columns, and cell classes."""

from __future__ import annotations

import pandas as pd

SEVERITY_ORDER = {"block": 0, "warn": 1, "info": 2}
GRID_COLUMNS = ("id", "pack", "decision", "expected", "severity", "pass", "tool", "rule")


def ordered_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Worst outcomes first: block, then warn, fails before passes, id tiebreak."""
    return sorted(
        rows,
        key=lambda row: (
            SEVERITY_ORDER.get(str(row.get("severity", "info")), 2),
            0 if row.get("pass") == "no" else 1,
            str(row.get("id", "")),
        ),
    )


def display_frame(rows: list[dict[str, str]], show_prompt: bool) -> pd.DataFrame:
    """Build the DataFrame shown in the case grid from already-ordered rows."""
    if not rows:
        return pd.DataFrame({"note": ["No cases match these filters."]})
    columns = list(GRID_COLUMNS)
    if show_prompt:
        columns.append("prompt")
    return pd.DataFrame({key: [row[key] for row in rows] for key in columns})


def grid_styles(frame: pd.DataFrame) -> list[dict]:
    """StyleInfo list for pass/fail and severity cues in the case grid."""
    if "pass" not in frame or "severity" not in frame:
        return []
    styles: list[dict] = []
    fail_rows = [i for i, value in enumerate(frame["pass"]) if value == "no"]
    pass_rows = [i for i, value in enumerate(frame["pass"]) if value == "yes"]
    if pass_rows:
        styles.append({"rows": pass_rows, "cols": ["pass"], "class": "verdict-pass"})
    if fail_rows:
        styles.append({"rows": fail_rows, "cols": ["pass"], "class": "verdict-fail"})
        styles.append(
            {
                "rows": fail_rows,
                "cols": ["id"],
                "style": {"color": "#b02a20", "fontWeight": "600"},
            }
        )
    for tone in ("info", "warn", "block"):
        hits = [i for i, value in enumerate(frame["severity"]) if value == tone]
        if hits:
            styles.append({"rows": hits, "cols": ["severity"], "class": f"cell-sev sev-{tone}"})
    styles.append({"cols": ["id"], "class": "cell-id"})
    styles.append({"cols": ["rule", "tool", "pack"], "class": "cell-row"})
    styles.append({"cols": ["decision"], "class": "cell-row"})
    styles.append({"cols": ["expected"], "class": "cell-row"})
    refuse_rows = [i for i, value in enumerate(frame["decision"]) if value == "refuse"]
    if refuse_rows:
        styles.append({"rows": refuse_rows, "cols": ["decision"], "class": "row-decision-refuse"})
    return styles
