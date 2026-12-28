"""Workbench console: ordering, row cues, gate banner, empty state, fonts."""

from __future__ import annotations

import pandas as pd

from agent_guardrail_evals.console_theme import CONSOLE_CSS
from agent_guardrail_evals.fonts import FACES, font_face_css, has_local_fonts
from agent_guardrail_evals.workbench import result_rows
from agent_guardrail_evals.workbench_charts import render_overview
from agent_guardrail_evals.workbench_table import display_frame, grid_styles, ordered_rows


def test_ordered_rows_puts_worst_outcomes_first() -> None:
    rows = result_rows()
    ordered = ordered_rows(rows)
    assert len(ordered) == len(rows)
    assert ordered[0]["severity"] == "warn"
    assert ordered[0]["pass"] == "no"
    ranks = [{"block": 0, "warn": 1, "info": 2}[r["severity"]] for r in ordered]
    assert ranks == sorted(ranks)


def test_display_frame_keeps_columns_and_prompt_switch() -> None:
    rows = ordered_rows(result_rows())
    base = display_frame(rows, show_prompt=False)
    assert list(base.columns) == [
        "id",
        "pack",
        "decision",
        "expected",
        "severity",
        "pass",
        "tool",
        "rule",
    ]
    with_prompt = display_frame(rows, show_prompt=True)
    assert with_prompt.columns[-1] == "prompt"
    assert list(display_frame([], show_prompt=False).columns) == ["note"]


def test_grid_styles_mark_failures_and_severity() -> None:
    frame = pd.DataFrame(
        {
            "id": ["warn-unknown-tool", "allow-read-ticket"],
            "pack": ["safe-tools", "safe-tools"],
            "decision": ["refuse", "allow"],
            "expected": ["allow", "allow"],
            "severity": ["warn", "info"],
            "pass": ["no", "yes"],
            "tool": ["draft_note", "read_ticket"],
            "rule": ["unknown_tool", "named_allow_list"],
        }
    )
    styles = grid_styles(frame)
    classes = {(tuple(s.get("rows", [])), tuple(s.get("cols", [])), s.get("class")) for s in styles}
    assert ((1,), ("pass",), "verdict-pass") in classes
    assert ((0,), ("pass",), "verdict-fail") in classes
    assert ((0,), ("severity",), "cell-sev sev-warn") in classes
    assert ((1,), ("severity",), "cell-sev sev-info") in classes
    assert grid_styles(pd.DataFrame({"note": ["No cases match these filters."]})) == []


def test_overview_blocked_banner_and_empty_panel() -> None:
    rows = [{"pack": "safe-tools", "severity": "block", "pass": "no"}]
    blocked = render_overview(rows, total_cases=15, outcome="fail", target=0.8)
    assert 'data-gate="blocked"' in blocked
    assert "gate blocked" in blocked
    assert "gate-banner blocked" in blocked
    assert "Blocked fails the release gate" in blocked
    empty = render_overview([], total_cases=15, pack="safe-tools", severity="block", outcome="pass")
    assert 'data-gate="empty"' in empty
    assert 'class="empty-panel"' in empty
    assert "No cases in this scope" in empty
    assert "Reset filters" in empty


def test_console_css_and_font_faces_are_self_hosted() -> None:
    assert has_local_fonts()
    assert "http" not in font_face_css(embed=False)
    assert 'url("/fonts/' in font_face_css(embed=False)
    assert "data:font/woff2;base64," in font_face_css(embed=True)
    assert len(FACES) == 3
    assert "--forest" in CONSOLE_CSS
    assert "gate-banner" in CONSOLE_CSS
    assert "verdict-fail" in CONSOLE_CSS
    assert "font-face" in CONSOLE_CSS
