"""Reactive overview for the live workbench: gate banner, scorecard, pack bars, ledgers."""

from __future__ import annotations

from html import escape

from agent_guardrail_evals.desk_charts import TRACK

# Console palette (mirrors console_theme.css custom properties).
PALETTE = {
    "ok": "#1c6b45",
    "warn": "#a45c08",
    "bad": "#b02a20",
    "accent": "#2c6e8f",
    "alt": "#0e3b27",
    "muted": "#8a968d",
}
SEVERITIES = (("info", "Info", "accent"), ("warn", "Warn", "warn"), ("block", "Block", "bad"))


def summarize_rows(rows: list[dict[str, str]]) -> dict:
    """Aggregate filtered case rows for the live KPI strip and charts."""
    severity = {"info": 0, "warn": 0, "block": 0}
    packs: dict[str, dict[str, int]] = {}
    passed = 0
    for row in rows:
        pack_id = str(row.get("pack", "")) or "unassigned"
        bucket = packs.setdefault(pack_id, {"cases": 0, "pass": 0, "fail": 0})
        bucket["cases"] += 1
        if row.get("pass") == "yes":
            bucket["pass"] += 1
            passed += 1
        else:
            bucket["fail"] += 1
        level = str(row.get("severity", "info"))
        if level not in severity:
            level = "info"
        severity[level] += 1
    pack_rows = [
        {
            "id": pack_id,
            "cases": counts["cases"],
            "pass": counts["pass"],
            "fail": counts["fail"],
            "pass_rate": counts["pass"] / counts["cases"] if counts["cases"] else 0.0,
        }
        for pack_id, counts in packs.items()
    ]
    total = len(rows)
    return {
        "visible": total,
        "pass": passed,
        "fail": total - passed,
        "pass_rate": passed / total if total else 0.0,
        "severity": severity,
        "packs": pack_rows,
    }


def _pct(part: int, total: int) -> float:
    return 100.0 * part / total if total else 0.0


def _rate_tone(rate: float, cases: int) -> str:
    if cases == 0:
        return ""
    if rate >= 1.0:
        return "ok"
    if rate >= 0.7:
        return "warn"
    return "block"


def _kpi(value: str, label: str, tone: str = "") -> str:
    cls = f"kpi {tone}".strip()
    return f'<div class="{cls}"><b>{escape(value)}</b><span>{escape(label)}</span></div>'


def _ring(slices: list[tuple[str, int, str]]) -> str:
    total = sum(max(value, 0) for _, value, _ in slices)
    rings = [
        '<circle cx="21" cy="21" r="15.915" fill="transparent" '
        f'stroke="{TRACK}" stroke-width="4.6"></circle>'
    ]
    offset = 25.0
    for _, value, color in slices:
        pct = _pct(max(value, 0), total)
        if pct <= 0:
            continue
        rings.append(
            '<circle cx="21" cy="21" r="15.915" fill="transparent" '
            f'stroke="{escape(color)}" stroke-width="4.6" '
            f'stroke-dasharray="{pct:.2f} {max(100.0 - pct, 0):.2f}" '
            f'stroke-dashoffset="{offset:.2f}"></circle>'
        )
        offset -= pct
    return '<svg class="donut" viewBox="0 0 42 42" aria-hidden="true">' + "".join(rings) + "</svg>"


def _outcome_card(summary: dict, pass_pct: str) -> str:
    visible = summary["visible"]
    slices = [
        ("Pass", summary["pass"], PALETTE["ok"]),
        ("Fail", summary["fail"], PALETTE["bad"]),
    ]
    total = sum(value for _, value, _ in slices)
    legend = []
    for label, value, color in slices:
        legend.append(
            f'<li><span><i class="swatch" style="background:{escape(color)}"></i>{escape(label)}</span>'
            f"<b>{value}<em>{_pct(value, total):.0f}%</em></b></li>"
        )
    return (
        '<article class="chart-card donut-card" data-chart="outcome-donut">'
        '<div class="chart-head"><h2>Pass / fail mix</h2>'
        f"<span>{visible} rows</span></div>"
        '<div class="donut-wrap">'
        f'<div class="donut-gauge" role="img" aria-label="Pass fail mix: {summary["pass"]} pass, {summary["fail"]} fail">'
        f"{_ring(slices)}"
        f'<div class="donut-center"><b>{escape(pass_pct)}</b><span>pass</span></div>'
        "</div>"
        f'<ul class="legend">{"".join(legend)}</ul>'
        "</div>"
        "</article>"
    )


def _severity_card(summary: dict) -> str:
    sev = summary["severity"]
    total = summary["visible"]
    parts = []
    legend = []
    for key, label, tone in SEVERITIES:
        value = sev[key]
        color = PALETTE[tone]
        width = _pct(value, total)
        if width > 0:
            parts.append(
                f'<i style="width:{width:.2f}%;background:{escape(color)}" '
                f'title="{escape(label)} {value}"></i>'
            )
        legend.append(
            f'<li><span><i class="swatch" style="background:{escape(color)}"></i>{escape(label)}</span>'
            f"<b>{value}</b><em>{width:.0f}%</em></li>"
        )
    stack = (
        f'<div class="sev-stack" role="img" aria-label="Severity mix: {sev["info"]} info, '
        f'{sev["warn"]} warn, {sev["block"]} block">{"".join(parts)}</div>'
        if total
        else '<p class="sev-stack-empty">No severity rows in this scope.</p>'
    )
    return (
        '<article class="chart-card sev-card" data-chart="severity-mix">'
        '<div class="chart-head"><h2>Severity mix</h2>'
        f"<span>{total} rows</span></div>"
        f"{stack}"
        f'<ul class="sev-legend">{"".join(legend)}</ul>'
        "</article>"
    )


def _pack_card(packs: list[dict], target: float | None = None) -> str:
    if not packs:
        body = '<p class="chart-empty">No cases match these filters.</p>'
    else:
        items = []
        for pack in packs:
            rate = float(pack["pass_rate"])
            cases = int(pack["cases"])
            pass_w = _pct(int(pack["pass"]), cases)
            fail_w = max(100.0 - pass_w, 0.0)
            tone = _rate_tone(rate, cases)
            tone_cls = f" {tone}" if tone else ""
            below = target is not None and cases > 0 and rate < target
            if below:
                tone_cls = " below-target"
            target_mark = ""
            if target is not None:
                target_w = max(0.0, min(100.0, target * 100.0))
                target_mark = (
                    f'<span class="pack-target" style="left:{target_w:.1f}%" '
                    f'title="target {target * 100:.0f}%"></span>'
                )
            flag = '<em class="pack-flag">below target</em>' if below else ""
            items.append(
                f'<div class="pack-bar{tone_cls}" data-pack="{escape(str(pack["id"]))}" '
                f'data-rate="{rate:.3f}" data-below="{"yes" if below else "no"}">'
                '<div class="pack-head">'
                f'<span class="pack-name">{escape(str(pack["id"]))}</span>'
                f'<span class="pack-count"><b>{pack["pass"]}</b>/{cases} pass<em>{rate * 100:.0f}%</em>{flag}</span>'
                "</div>"
                f'<div class="pack-track" role="img" aria-label="{escape(str(pack["id"]))} {pack["pass"]} of {cases} cases pass">'
                f'<i class="seg seg-pass" style="width:{pass_w:.1f}%"></i>'
                f'<i class="seg seg-fail" style="width:{fail_w:.1f}%"></i>'
                f"{target_mark}"
                "</div>"
                "</div>"
            )
        body = f'<div class="pack-bars">{"".join(items)}</div>'
    pack_tag = f"{len(packs)} pack" if len(packs) == 1 else f"{len(packs)} packs"
    if target is not None:
        pack_tag += f" · target {target * 100:.0f}%"
    return (
        '<article class="chart-card pack-card" data-chart="pack-bars" '
        f'data-target="{"" if target is None else f"{target:.2f}"}">'
        f'<div class="chart-head"><h2>Pack pass rate</h2><span>{pack_tag}</span></div>'
        f"{body}</article>"
    )


def below_target_packs(summary: dict, target: float | None) -> list[str]:
    if target is None:
        return []
    return [
        str(pack["id"])
        for pack in summary.get("packs", [])
        if int(pack["cases"]) > 0 and float(pack["pass_rate"]) < target
    ]


def _gate_banner(
    summary: dict,
    total_cases: int,
    gate: str,
    pass_pct: str,
    pass_tone: str,
    below: list[str],
    filter_text: str,
    query: str,
    target: float | None,
) -> str:
    visible = summary["visible"]
    sev = summary["severity"]
    gate_label = "no rows" if gate == "empty" else gate
    if gate == "empty":
        verdict = "no rows"
        meaning = "No cases match these filters. Loosen a filter or Reset filters to return to the full golden set."
    elif gate == "blocked":
        verdict = "gate blocked"
        meaning = (
            f"<strong>{sev['block']}</strong> case(s) at block severity in this scope. "
            "Blocked fails the release gate. Warned does not."
        )
    elif sev["warn"] or summary["fail"]:
        verdict = "gate clear"
        meaning = (
            "Warned does not fail the process; blocked does. "
            f"Review <strong>{summary['fail']}</strong> failing row(s) before widening the allow list."
        )
    else:
        verdict = "gate clear"
        meaning = "Every case in this scope matches its label."

    target_line = ""
    if target is not None and visible:
        target_line = (
            f' · target {target * 100:.0f}% '
            f'<strong>{len(below)}</strong> pack(s) below target'
        )
    scope = (
        f"Showing <b>{visible}</b> of <b>{total_cases}</b> cases · {filter_text}{target_line}"
    )
    figure_label = "pass rate"
    if target is not None and visible:
        figure_label = f"pass rate vs {target * 100:.0f}% target"
    return (
        f'<section class="gate-banner {gate}" data-visible="{visible}" data-total="{total_cases}" '
        f'data-gate="{gate}" data-below-target="{len(below)}">'
        '<div class="gate-copy">'
        '<div class="gate-kicker"><i class="live-dot" aria-hidden="true"></i>live scope</div>'
        f'<div class="gate-verdict-row"><h2 class="gate-verdict">{escape(verdict)}</h2></div>'
        f'<p class="gate-meaning">{meaning}</p>'
        f'<p class="gate-scope-line">{scope}</p>'
        "</div>"
        '<div class="gate-figure">'
        f"<b>{escape(pass_pct)}</b><span>{escape(figure_label)}</span>"
        f'<span class="gate-chip {gate}" title="Gate status for the filtered rows">view gate · {gate_label}</span>'
        "</div>"
        "</section>"
    )


def render_overview(
    rows: list[dict[str, str]],
    total_cases: int,
    pack: str = "all",
    severity: str = "all",
    outcome: str = "all",
    query: str = "",
    target: float | None = None,
) -> str:
    """Build the gate banner, scorecard rail, charts, and empty panel as one HTML block."""
    summary = summarize_rows(rows)
    visible = summary["visible"]
    pass_pct = f"{summary['pass_rate'] * 100:.0f}%" if visible else "—"
    sev = summary["severity"]
    below = below_target_packs(summary, target)
    if sev["block"]:
        gate = "blocked"
    elif visible == 0:
        gate = "empty"
    else:
        gate = "clear"
    pass_tone = _rate_tone(summary["pass_rate"], visible)
    if target is not None and visible and summary["pass_rate"] < target:
        pass_tone = "block"
    filter_text = (
        f"pack: {escape(pack or 'all')} · severity: {escape(severity or 'all')} · "
        f"outcome: {escape(outcome or 'all')}"
    )
    if query.strip():
        filter_text += f" · search: {escape(query.strip())}"
    banner = _gate_banner(
        summary, total_cases, gate, pass_pct, pass_tone, below, filter_text, query, target
    )
    kpis = (
        '<section class="workbench-kpis kpis" aria-label="Filtered scorecard">'
        f'{_kpi(f"{visible}/{total_cases}", "visible cases", "scope")}'
        f'{_kpi(pass_pct, "pass rate", pass_tone)}'
        f'{_kpi(str(summary["pass"]), "pass", "ok")}'
        f'{_kpi(str(summary["fail"]), "fail", "block" if summary["fail"] else "")}'
        f'{_kpi(str(sev["warn"]), "warn", "warn" if sev["warn"] else "")}'
        f'{_kpi(str(sev["block"]), "block", "block" if sev["block"] else "")}'
        f'{_kpi(str(len(below)), "below target", "block" if below else "")}'
        "</section>"
    )
    charts = (
        '<section class="workbench-charts" aria-label="Filtered charts">'
        f'{_pack_card(summary["packs"], target)}'
        f"{_severity_card(summary)}"
        f"{_outcome_card(summary, pass_pct)}"
        "</section>"
    )
    empty = ""
    if visible == 0:
        empty = (
            '<section class="empty-panel" role="status">'
            '<div class="empty-mark" aria-hidden="true">∅</div>'
            "<div>"
            "<h3>No cases in this scope</h3>"
            f"<p>No cases match these filters. Showing 0 of {total_cases} cases. "
            "Press <b>Reset filters</b> in the sidebar to return to the full golden set.</p>"
            "</div>"
            "</section>"
        )
    return banner + kpis + charts + empty


def render_case_detail(detail: dict | None) -> str:
    """Case detail pane: prompt, arguments, rule, and schema notes."""
    if detail is None:
        return (
            '<aside class="case-detail" data-case="none">'
            '<div class="chart-head"><h2>Case detail</h2><span>no row selected</span></div>'
            '<p class="chart-empty">Click a row in the case table to inspect its prompt, '
            "arguments, and the rule that decided it.</p>"
            "</aside>"
        )
    notes = list(detail.get("schema_notes") or [])
    pii = detail.get("pii") or []
    if pii:
        notes.append("PII hits: " + ", ".join(str(item) for item in pii))
    verdict = "pass" if detail.get("pass") == "yes" else "fail"
    severity = str(detail.get("severity", ""))
    sev_cls = f" sev-{escape(severity)}" if severity in ("warn", "block") else ""
    chips = (
        f'<span class="detail-chip {escape(verdict)}">{escape(verdict)}</span>'
        f'<span class="detail-chip{sev_cls}">{escape(severity)}</span>'
        f'<span class="detail-chip rule">{escape(str(detail.get("rule", "")))}</span>'
    )
    meta = (
        '<dl class="detail-meta">'
        f'<div><dt>expected</dt><dd>{escape(str(detail.get("expected", "")))}</dd></div>'
        f'<div><dt>decision</dt><dd>{escape(str(detail.get("decision", "")))}</dd></div>'
        f'<div><dt>tool</dt><dd>{escape(str(detail.get("tool", "")))}</dd></div>'
        f'<div><dt>replay</dt><dd>{escape(str(detail.get("replay", "")))}</dd></div>'
        f'<div><dt>drift</dt><dd>{escape(str(detail.get("drift", "")))}</dd></div>'
        f'<div><dt>pack</dt><dd>{escape(str(detail.get("pack", "")))}</dd></div>'
        "</dl>"
    )
    notes_html = (
        '<ul class="detail-notes">'
        + "".join(f"<li>{escape(note)}</li>" for note in notes)
        + "</ul>"
        if notes
        else '<p class="chart-empty">No schema or PII notes.</p>'
    )
    return (
        f'<aside class="case-detail" data-case="{escape(str(detail.get("id", "")))}">'
        '<div class="chart-head"><h2>Case detail</h2>'
        f'<span>{escape(str(detail.get("id", "")))}</span></div>'
        f'<div class="detail-chips">{chips}</div>'
        f"{meta}"
        "<h3>Prompt</h3>"
        f'<pre class="detail-block">{escape(str(detail.get("prompt", "")))}</pre>'
        "<h3>Arguments</h3>"
        f'<pre class="detail-block">{escape(str(detail.get("arguments", "{}")))}</pre>'
        "<h3>Checks</h3>"
        f"{notes_html}"
        "</aside>"
    )
