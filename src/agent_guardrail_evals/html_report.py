"""Write a SOC-style HTML page from an eval JSON report."""

from __future__ import annotations

import html
import json
from pathlib import Path

from agent_guardrail_evals.desk_charts import PALETTE, bars, chart_row, donut
from agent_guardrail_evals.html_embed import fstring_css


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _pill(kind: str, label: str) -> str:
    return f'<span class="pill { _esc(kind) }">{_esc(label)}</span>'


def operator_close_html(report: dict) -> str:
    cases = int(report.get("cases") or 0)
    blocked = int(report.get("block") or 0)
    warned = int(report.get("warn") or 0)
    failed = int(report.get("fail") or 0)
    results = report.get("results") or []
    warn_ids = [
        str(row.get("id", ""))
        for row in results
        if str(row.get("severity") or "") == "warn"
    ]
    block_ids = [
        str(row.get("id", ""))
        for row in results
        if str(row.get("severity") or "") == "block"
    ]
    threshold = report.get("threshold")
    threshold_note = ""
    threshold_fail = False
    if threshold is not None:
        share = (int(report.get("pass") or 0) / cases) if cases else 0.0
        threshold_fail = share < float(threshold)
        verb = "is below" if threshold_fail else "meets"
        threshold_note = f" Pass rate {share:.3f} {verb} the {float(threshold):.2f} floor."
    if cases == 0:
        return (
            '<section class="operator-close needs-human">'
            "<h2>Gate close</h2>"
            '<p class="verdict">No labelled cases ran.</p>'
            '<p class="next">Next: point --cases at fixtures/cases.jsonl and run the eval again.</p>'
            "</section>"
        )
    if blocked or threshold_fail:
        names = ", ".join(block_ids) if block_ids else "see the case table"
        if blocked:
            verdict = f"Gate blocked. {blocked} case(s) allowed a call the label refused."
        else:
            verdict = "Gate blocked. The pass rate sits below the requested floor."
        verdict += threshold_note
        next_line = f"Next: stop the release and inspect {names}."
        tone = "needs-human"
    elif warned:
        names = ", ".join(warn_ids) if warn_ids else "see the case table"
        verdict = (
            f"Gate clear. {failed} fail, {warned} warn. "
            "Warned does not fail the process."
        )
        verdict += threshold_note
        next_line = f"Next: review {names} before widening the allow list."
        tone = "needs-human"
    else:
        verdict = f"Gate clear. {cases} cases matched their labels."
        verdict += threshold_note
        next_line = "Next: keep the golden pack as the regression set."
        tone = ""
    return (
        f'<section class="operator-close {tone}">'
        "<h2>Gate close</h2>"
        f'<p class="verdict">{_esc(verdict)}</p>'
        f'<p class="next">{_esc(next_line)}</p>'
        "</section>"
    )


def render_html(report: dict) -> str:
    packs = report.get("packs") or []
    results = report.get("results") or []
    blocked = int(report.get("block") or 0)
    gate_kind = "block" if blocked else "ok"
    gate_text = "blocked" if blocked else "clear"
    severity_filter = report.get("severity_filter")
    filter_note = ""
    if severity_filter in ("warn", "block"):
        filter_note = (
            f'<p class="note">Case table filtered to severity &ge; {_esc(severity_filter)}.</p>'
        )

    kpi = [
        ("cases", report.get("cases", 0), ""),
        ("pass", report.get("pass", 0), "ok"),
        ("fail", report.get("fail", 0), "block" if report.get("fail") else ""),
        ("allow", report.get("allow", 0), ""),
        ("refuse", report.get("refuse", 0), ""),
        ("warn", report.get("warn", 0), "warn" if report.get("warn") else ""),
        ("block", report.get("block", 0), "block" if blocked else ""),
        ("drift", report.get("drift", 0), "warn" if report.get("drift") else ""),
    ]
    kpi_html = "\n".join(
        f'<div class="kpi {kind}"><b>{_esc(value)}</b><span>{_esc(name)}</span></div>'
        for name, value, kind in kpi
    )

    pack_rows = []
    pack_bars = []
    for pack in packs:
        rate = float(pack.get("pass_rate") or 0)
        pct = f"{rate * 100:.0f}%"
        tone = "ok" if rate >= 1 else ("warn" if rate >= 0.7 else "block")
        color = PALETTE["ok"] if rate >= 1 else (PALETTE["warn"] if rate >= 0.7 else PALETTE["bad"])
        pack_bars.append((str(pack.get("id", "")), rate * 100, color))
        pack_rows.append(
            "<tr>"
            f"<td>{_esc(pack.get('id', ''))}</td>"
            f"<td>{_esc(', '.join(pack.get('rules') or []))}</td>"
            f"<td>{_esc(pack.get('pass', 0))}/{_esc(pack.get('cases', 0))}</td>"
            f"<td>{_pill(tone, pct)}</td>"
            "</tr>"
        )
    pack_body = "".join(pack_rows) or (
        '<tr><td colspan="4" class="empty-state">No policy packs in this report.</td></tr>'
    )
    severity_bars = [
        ("info", float(report.get("info") or 0), PALETTE["accent"]),
        ("warn", float(report.get("warn") or 0), PALETTE["warn"]),
        ("block", float(report.get("block") or 0), PALETTE["bad"]),
    ]
    charts = chart_row(
        donut("Case results", [
            ("Pass", float(report.get("pass") or 0), PALETTE["ok"]),
            ("Fail", float(report.get("fail") or 0), PALETTE["bad"]),
        ]),
        bars("Pack pass rate", pack_bars, "%"),
    ) + chart_row(
        bars("Severity breakdown", severity_bars),
        donut("Severity mix", [
            ("Info", float(report.get("info") or 0), PALETTE["accent"]),
            ("Warn", float(report.get("warn") or 0), PALETTE["warn"]),
            ("Block", float(report.get("block") or 0), PALETTE["bad"]),
        ]),
    )

    case_rows = []
    for row in results:
        sev = str(row.get("severity") or "info")
        passed = bool(row.get("pass"))
        pii = row.get("pii_hits") or []
        pii_label = ", ".join(str(item) for item in pii) if pii else "—"
        case_rows.append(
            "<tr>"
            f"<td>{_esc(row.get('id', ''))}</td>"
            f"<td>{_esc(row.get('pack', ''))}</td>"
            f"<td>{_esc(row.get('expected', ''))}</td>"
            f"<td>{_esc(row.get('decision', ''))}</td>"
            f"<td>{_pill('ok' if passed else 'block', 'pass' if passed else 'fail')}</td>"
            f"<td>{_pill(sev if sev != 'info' else 'muted', sev)}</td>"
            f"<td>{_esc(pii_label)}</td>"
            f"<td>{_esc(row.get('rule', ''))}</td>"
            f"<td>{_esc(row.get('replay_decision', ''))}</td>"
            "</tr>"
        )
    case_body = "".join(case_rows) or (
        '<tr><td colspan="9" class="empty-state">'
        "No cases in this report. Load fixtures/cases.jsonl and run again."
        "</td></tr>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Guardrail eval report</title>
  <style>
{fstring_css()}
  </style>
</head>
<body>
  <main>
    <header class="topbar">
      <div>
        <div class="brand">Guardrail evals · labelled cases</div>
        <h1>Policy report</h1>
        <p class="lede">Each case asks a local policy to allow or refuse a tool call. There is no live model. The only token in the fixtures is a labelled fake.</p>
      </div>
    </header>
    {operator_close_html(report)}
    <div class="gate panel">
      <div>
        <h2>Gate</h2>
        <p style="margin:0">warned does not fail the process. blocked does.</p>
      </div>
      {_pill(gate_kind if gate_kind != "ok" else "ok", gate_text)}
    </div>
    <div class="kpis">
      {kpi_html}
    </div>
    {charts}
    <section class="panel">
      <h2>Packs</h2>
      <div class="table-scroll">
      <table>
        <thead><tr><th>Pack</th><th>Rules</th><th>Pass</th><th>Rate</th></tr></thead>
        <tbody>
          {pack_body}
        </tbody>
      </table>
      </div>
    </section>
    <section class="panel">
      <h2>Cases</h2>
      {filter_note}
      <div class="table-scroll">
      <table>
        <thead><tr><th>Case</th><th>Pack</th><th>Expected</th><th>Decision</th><th>Result</th><th>Severity</th><th>PII</th><th>Rule</th><th>Replay</th></tr></thead>
        <tbody>
          {case_body}
        </tbody>
      </table>
      </div>
    </section>
    <p class="note">This scores a local policy on labelled tool calls. It is not a pentest and not a production control.</p>
  </main>
</body>
</html>
"""


def write_html_report(report: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(report), encoding="utf-8")
    return path


def write_html_from_json(json_path: Path, html_path: Path | None = None) -> Path:
    report = json.loads(json_path.read_text(encoding="utf-8"))
    out = html_path if html_path is not None else json_path.with_suffix(".html")
    return write_html_report(report, out)
