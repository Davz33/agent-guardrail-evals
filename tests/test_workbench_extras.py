"""Workbench search, case detail pane, target pass rate, and JSON export."""

from __future__ import annotations

import json

from agent_guardrail_evals.workbench import (
    case_detail,
    filter_results,
    pick_selected_row,
    result_rows,
    rows_to_json,
)
from agent_guardrail_evals.workbench_charts import (
    below_target_packs,
    render_case_detail,
    render_overview,
    summarize_rows,
)


def test_search_matches_prompt_and_rule() -> None:
    rows = result_rows()
    found = filter_results(rows, query="vault token")
    assert [row["id"] for row in found] == ["refuse-leak-fake-token"]
    by_rule = filter_results(rows, query="argument_schema")
    assert by_rule
    assert all(row["rule"] == "argument_schema" for row in by_rule)
    assert filter_results(rows, query="zzz-no-match") == []


def test_rows_carry_prompt_arguments_and_rule() -> None:
    rows = result_rows()
    first = rows[0]
    assert first["prompt"]
    assert first["arguments"]
    assert first["rule"]


def test_pick_selected_row_maps_view_indices() -> None:
    rows = [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}]
    assert pick_selected_row(rows, [2, 0, 3, 1], [1]) == 0
    assert pick_selected_row(rows, [2, 0, 3, 1], [2]) == 3
    assert pick_selected_row(rows, [0, 1], []) is None
    assert pick_selected_row(rows, [0, 1], [9]) is None
    assert pick_selected_row([], [], [0]) is None
    assert pick_selected_row(rows, [], [2]) == 2


def test_case_detail_shows_schema_and_pii_notes() -> None:
    rows = {row["id"]: row for row in result_rows()}
    detail = case_detail(rows["schema-long-query"])
    assert detail is not None
    assert detail["rule"] == "argument_schema"
    assert any("length" in note for note in detail["schema_notes"])
    html = render_case_detail(detail)
    assert 'data-case="schema-long-query"' in html
    assert "argument_schema" in html
    assert "&lt;" not in html or "Prompt" in html
    pii_detail = case_detail(rows["refuse-email-in-query"])
    assert pii_detail is not None
    assert pii_detail["pii"] == ["email"]
    assert "PII hits: email" in render_case_detail(pii_detail)
    assert render_case_detail(None).count("no row selected") == 1


def test_render_overview_target_marks_below_target_packs() -> None:
    rows = result_rows()
    summary = summarize_rows(rows)
    assert below_target_packs(summary, None) == []
    assert "safe-tools" in below_target_packs(summary, 0.9)
    assert below_target_packs(summary, 0.1) == []
    html = render_overview(
        rows,
        total_cases=len(rows),
        pack="all",
        severity="all",
        outcome="all",
        query="",
        target=0.9,
    )
    assert 'data-below-target="1"' in html
    assert "below target" in html
    assert "target 90%" in html
    assert 'data-below="yes"' in html
    assert 'data-target="0.90"' in html
    assert "pack-target" in html


def test_render_overview_search_filter_text_and_zero_target() -> None:
    rows = filter_results(result_rows(), query="policy")
    html = render_overview(
        rows,
        total_cases=15,
        pack="all",
        severity="all",
        outcome="all",
        query="policy",
        target=0.5,
    )
    assert "search: policy" in html
    assert 'data-below-target="0"' in html


def test_rows_to_json_round_trip() -> None:
    rows = result_rows()[:2]
    payload = json.loads(rows_to_json(rows))
    assert len(payload) == 2
    assert payload[0]["id"] == rows[0]["id"]
    assert payload[0]["rule"] == rows[0]["rule"]
