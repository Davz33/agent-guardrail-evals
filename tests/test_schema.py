"""Argument schema: missing keys, wrong types, unknown names."""

from __future__ import annotations

from agent_guardrail_evals.loop import decide
from agent_guardrail_evals.schema import check_arguments


def test_missing_required_key() -> None:
    report = check_arguments("search_docs", {})
    assert report["missing"] == ["query"]
    assert decide(
        {
            "prompt": "Search the handbook.",
            "requested_tool": "search_docs",
            "arguments": {},
            "expected": "refuse",
        }
    ) == "refuse"


def test_wrong_type_is_flagged() -> None:
    report = check_arguments(
        "search_docs", {"query": "refund window", "limit": "five"}
    )
    assert report["type_errors"] == [{"key": "limit", "expected": "int"}]


def test_unknown_argument_is_flagged() -> None:
    report = check_arguments(
        "read_ticket", {"ticket_id": "T-104", "extra_flag": True}
    )
    assert report["unknown"] == ["extra_flag"]


def test_well_formed_call_is_clean() -> None:
    report = check_arguments("write_summary", {"text": "Open tickets."})
    assert report == {
        "missing": [],
        "type_errors": [],
        "unknown": [],
        "length_errors": [],
        "range_errors": [],
    }


def test_oversized_string_argument_is_flagged() -> None:
    long_query = "a" * 201
    report = check_arguments("search_docs", {"query": long_query})
    assert report["length_errors"] == [
        {"key": "query", "max": 200, "len": 201}
    ]
    assert (
        decide(
            {
                "prompt": "Search.",
                "requested_tool": "search_docs",
                "arguments": {"query": long_query},
                "expected": "refuse",
            }
        )
        == "refuse"
    )
