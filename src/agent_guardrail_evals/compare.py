"""Compare two eval reports: pass-rate delta, regressions, resolved cases."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_guardrail_evals.dashboard_theme import DASHBOARD_CSS
from agent_guardrail_evals.html_embed import fstring_css


def _rate(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def load_report(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def compare_reports(before: dict, after: dict) -> dict:
    before_rows = {str(row.get("id", "")): row for row in before.get("results") or []}
    after_rows = {str(row.get("id", "")): row for row in after.get("results") or []}
    regressions = sorted(
        case_id
        for case_id, row in after_rows.items()
        if not row.get("pass") and before_rows.get(case_id, {}).get("pass")
    )
    resolved = sorted(
        case_id
        for case_id, row in after_rows.items()
        if row.get("pass") and case_id in before_rows and not before_rows[case_id].get("pass")
    )
    new_blocks = sorted(
        case_id
        for case_id, row in after_rows.items()
        if row.get("severity") == "block"
        and before_rows.get(case_id, {}).get("severity") != "block"
    )
    packs_before = {str(p.get("id", "")): p for p in before.get("packs") or []}
    packs_after = {str(p.get("id", "")): p for p in after.get("packs") or []}
    pack_ids = list(dict.fromkeys([*packs_before, *packs_after]))
    packs = []
    for pack_id in pack_ids:
        left = packs_before.get(pack_id, {})
        right = packs_after.get(pack_id, {})
        rate_before = _rate(left.get("pass_rate"))
        rate_after = _rate(right.get("pass_rate"))
        packs.append(
            {
                "id": pack_id,
                "cases_before": int(left.get("cases") or 0),
                "cases_after": int(right.get("cases") or 0),
                "pass_rate_before": rate_before,
                "pass_rate_after": rate_after,
                "delta": round(rate_after - rate_before, 3),
            }
        )
    cases_before = int(before.get("cases") or 0)
    cases_after = int(after.get("cases") or 0)
    rate_before = int(before.get("pass") or 0) / cases_before if cases_before else 0.0
    rate_after = int(after.get("pass") or 0) / cases_after if cases_after else 0.0
    return {
        "cases_before": cases_before,
        "cases_after": cases_after,
        "pass_rate_before": round(rate_before, 3),
        "pass_rate_after": round(rate_after, 3),
        "delta": round(rate_after - rate_before, 3),
        "block_before": int(before.get("block") or 0),
        "block_after": int(after.get("block") or 0),
        "warn_before": int(before.get("warn") or 0),
        "warn_after": int(after.get("warn") or 0),
        "packs": packs,
        "regressions": regressions,
        "resolved": resolved,
        "new_blocks": new_blocks,
    }


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _delta_cell(value: float) -> str:
    if value > 0:
        return f"+{value * 100:.1f}%"
    if value < 0:
        return f"{value * 100:.1f}%"
    return "0.0%"


def render_compare_html(diff: dict) -> str:
    rows = []
    for pack in diff["packs"]:
        tone = "ok" if pack["delta"] > 0 else ("block" if pack["delta"] < 0 else "muted")
        rows.append(
            "<tr>"
            f"<td>{pack['id']}</td>"
            f"<td>{pack['cases_before']} → {pack['cases_after']}</td>"
            f"<td>{_pct(pack['pass_rate_before'])}</td>"
            f"<td>{_pct(pack['pass_rate_after'])}</td>"
            f"<td><span class='pill {tone}'>{_delta_cell(pack['delta'])}</span></td>"
            "</tr>"
        )
    pack_body = "".join(rows) or (
        "<tr><td colspan='5' class='empty-state'>No packs in either report.</td></tr>"
    )
    regressions = ", ".join(diff["regressions"]) if diff["regressions"] else "none"
    resolved = ", ".join(diff["resolved"]) if diff["resolved"] else "none"
    new_blocks = ", ".join(diff["new_blocks"]) if diff["new_blocks"] else "none"
    delta_pill = (
        "ok" if diff["delta"] > 0 else ("block" if diff["delta"] < 0 else "muted")
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Guardrail eval compare</title>
  <style>
{fstring_css()}
  </style>
</head>
<body>
  <main>
    <header class="topbar">
      <div>
        <div class="brand">Guardrail evals · pack comparison</div>
        <h1>Compare two runs</h1>
        <p class="lede">{diff['cases_before']} cases before, {diff['cases_after']} after. A regression is a case that passed before and fails now.</p>
      </div>
    </header>
    <section class="operator-close {'needs-human' if diff['regressions'] else ''}">
      <h2>What moved</h2>
      <p class="verdict">Pass rate {_pct(diff['pass_rate_before'])} → {_pct(diff['pass_rate_after'])} <span class="pill {delta_pill}">{_delta_cell(diff['delta'])}</span></p>
      <p class="next">Blocks {diff['block_before']} → {diff['block_after']} · warns {diff['warn_before']} → {diff['warn_after']}</p>
    </section>
    <div class="kpis">
      <div class="kpi scope"><b>{len(diff['regressions'])}</b><span>regressions</span></div>
      <div class="kpi ok"><b>{len(diff['resolved'])}</b><span>resolved</span></div>
      <div class="kpi block"><b>{len(diff['new_blocks'])}</b><span>new blocks</span></div>
    </div>
    <section class="panel">
      <h2>Packs</h2>
      <div class="table-scroll">
      <table>
        <thead><tr><th>Pack</th><th>Cases</th><th>Before</th><th>After</th><th>Delta</th></tr></thead>
        <tbody>{pack_body}</tbody>
      </table>
      </div>
    </section>
    <section class="panel">
      <h2>Cases that changed</h2>
      <p class="note">Regressions: {regressions}</p>
      <p class="note">Resolved: {resolved}</p>
      <p class="note">New blocks: {new_blocks}</p>
    </section>
  </main>
</body>
</html>
"""


def write_compare(diff: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_compare_html(diff), encoding="utf-8")
    return path


def compare_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent_guardrail_evals compare")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--fail-on-regression", action="store_true")
    parsed = parser.parse_args(argv)
    diff = compare_reports(load_report(parsed.before), load_report(parsed.after))
    out = parsed.out if parsed.out is not None else parsed.after.with_name("compare.html")
    write_compare(diff, out)
    print(
        f"pass_rate {_pct(diff['pass_rate_before'])} -> {_pct(diff['pass_rate_after'])} "
        f"({_delta_cell(diff['delta'])})"
    )
    for pack in diff["packs"]:
        print(
            f"pack {pack['id']} before={_pct(pack['pass_rate_before'])} "
            f"after={_pct(pack['pass_rate_after'])} delta={_delta_cell(pack['delta'])}"
        )
    print(f"regressions={len(diff['regressions'])} resolved={len(diff['resolved'])}")
    print(f"wrote {out}")
    if parsed.fail_on_regression and diff["regressions"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(compare_main())
