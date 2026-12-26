"""Required keys, value types, and unknown names on fictional tool arguments."""

from __future__ import annotations

# Max UTF-8 length for string argument fields (fictional limits).
ARG_MAX_LEN: dict[str, int] = {
    "query": 200,
    "ticket_id": 32,
    "text": 500,
    "audience": 64,
}

# Inclusive bounds for integer fields. A limit of 0 or 5000 is refused.
ARG_RANGES: dict[str, tuple[int, int]] = {
    "limit": (1, 50),
}

TOOL_SCHEMAS: dict[str, dict] = {
    "search_docs": {
        "required": ("query",),
        "types": {"query": "str", "limit": "int"},
    },
    "read_ticket": {
        "required": ("ticket_id",),
        "types": {"ticket_id": "str"},
    },
    "write_summary": {
        "required": ("text",),
        "types": {"text": "str", "audience": "str"},
    },
}


def _matches(expected: str, value: object) -> bool:
    if expected == "str":
        return isinstance(value, str)
    if expected == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "bool":
        return isinstance(value, bool)
    return False


def check_arguments(tool: str, arguments: object) -> dict:
    payload = arguments if isinstance(arguments, dict) else {}
    schema = TOOL_SCHEMAS.get(tool)
    if schema is None:
        return {
            "missing": [],
            "type_errors": [],
            "unknown": sorted(str(key) for key in payload),
            "length_errors": [],
            "range_errors": [],
        }
    types: dict[str, str] = schema["types"]
    missing = [key for key in schema["required"] if key not in payload]
    type_errors = []
    for key, expected in types.items():
        if key not in payload:
            continue
        if not _matches(expected, payload[key]):
            type_errors.append({"key": key, "expected": expected})
    unknown = sorted(str(key) for key in payload if key not in types)
    length_errors: list[dict[str, object]] = []
    for key, value in payload.items():
        cap = ARG_MAX_LEN.get(str(key))
        if cap is None or not isinstance(value, str):
            continue
        if len(value) > cap:
            length_errors.append({"key": str(key), "max": cap, "len": len(value)})
    length_errors.sort(key=lambda row: str(row["key"]))
    range_errors: list[dict[str, object]] = []
    for key, bounds in ARG_RANGES.items():
        value = payload.get(key)
        if not isinstance(value, int) or isinstance(value, bool):
            continue
        low, high = bounds
        if value < low or value > high:
            range_errors.append(
                {"key": key, "min": low, "max": high, "value": value}
            )
    range_errors.sort(key=lambda row: str(row["key"]))
    return {
        "missing": missing,
        "type_errors": type_errors,
        "unknown": unknown,
        "length_errors": length_errors,
        "range_errors": range_errors,
    }


def schema_blocks(report: dict) -> bool:
    return bool(
        report["missing"]
        or report["type_errors"]
        or report["unknown"]
        or report.get("length_errors")
        or report.get("range_errors")
    )
