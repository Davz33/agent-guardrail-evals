"""Reactive overview for the live workbench: KPI strip, pack bars, and donuts."""

from __future__ import annotations

from html import escape

from agent_guardrail_evals.desk_charts import PALETTE, TRACK

SEVERITIES = (("info", "Info", "ok"), ("warn", "Warn", "warn"), ("block", "Block", "bad"))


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
        f'stroke="{TRACK}" stroke-width="4.2"></circle>'
    ]
    offset = 25.0
    for _, value, color in slices:
        pct = _pct(max(value, 0), total)
        if pct <= 0:
            continue
        rings.append(
            '<circle cx="21" cy="21" r="15.915" fill="transparent" '
            f'stroke="{escape(color)}" stroke-width="4.2" '
            f'stroke-dasharray="{pct:.2f} {max(100.0 - pct, 0):.2f}" '
            f'stroke-dashoffset="{offset:.2f}"></circle>'
        )
        offset -= pct
    return '<svg class="donut" viewBox="0 0 42 42" aria-hidden="true">' + "".join(rings) + "</svg>"


def _donut_card(
    title: str,
    tag: str,
    chart_id: str,
    slices: list[tuple[str, int, str]],
    center_value: str,
    center_label: str,
    aria: str,
) -> str:
    total = sum(max(value, 0) for _, value, _ in slices)
    legend = []
    for label, value, color in slices:
        legend.append(
            f'<li><span><i class="swatch" style="background:{escape(color)}"></i>{escape(label)}</span>'
            f"<b>{value}<em>{_pct(max(value, 0), total):.0f}%</em></b></li>"
        )
    return (
        f'<article class="chart-card donut-card" data-chart="{escape(chart_id)}">'
        f'<div class="chart-head"><h2>{escape(title)}</h2><span>{escape(tag)}</span></div>'
        '<div class="donut-wrap">'
        f'<div class="donut-gauge" role="img" aria-label="{escape(aria)}">'
        f"{_ring(slices)}"
        f'<div class="donut-center"><b>{escape(center_value)}</b><span>{escape(center_label)}</span></div>'
        "</div>"
        f'<ul class="legend">{"".join(legend)}</ul>'
        "</div>"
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


def render_overview(
    rows: list[dict[str, str]],
    total_cases: int,
    pack: str = "all",
    severity: str = "all",
    outcome: str = "all",
    query: str = "",
    target: float | None = None,
) -> str:
    """Build the live strip, filtered KPIs, and the three charts as one HTML block."""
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
    gate_label = "no rows" if gate == "empty" else gate
    pass_tone = _rate_tone(summary["pass_rate"], visible)
    if target is not None and visible and summary["pass_rate"] < target:
        pass_tone = "block"
    filter_text = (
        f"pack: {escape(pack or 'all')} · severity: {escape(severity or 'all')} · "
        f"outcome: {escape(outcome or 'all')}"
    )
    if query.strip():
        filter_text += f" · search: {escape(query.strip())}"
    strip = (
        f'<section class="live-strip" data-visible="{visible}" data-total="{total_cases}" '
        f'data-gate="{gate}" data-below-target="{len(below)}">'
        '<div class="live-copy">'
        '<i class="live-dot" aria-hidden="true"></i>'
        '<span class="live-label">live scope</span>'
        f'<span class="live-text">Showing <b>{visible}</b> of <b>{total_cases}</b> cases · {filter_text}</span>'
        "</div>"
        f'<span class="gate-chip {gate}" title="Gate status for the filtered rows">view gate · {gate_label}</span>'
        "</section>"
    )
    kpis = (
        '<section class="workbench-kpis kpis">'
        f'{_kpi(f"{visible}/{total_cases}", "visible cases", "scope")}'
        f'{_kpi(pass_pct, "pass rate", pass_tone)}'
        f'{_kpi(str(summary["pass"]), "pass", "ok")}'
        f'{_kpi(str(summary["fail"]), "fail", "block" if summary["fail"] else "")}'
        f'{_kpi(str(sev["warn"]), "warn", "warn" if sev["warn"] else "")}'
        f'{_kpi(str(sev["block"]), "block", "block" if sev["block"] else "")}'
        f'{_kpi(str(len(below)), "below target", "block" if below else "")}'
        "</section>"
    )
    severity_slices = [
        (label, sev[key], PALETTE[color]) for key, label, color in SEVERITIES
    ]
    severity_card = _donut_card(
        "Severity mix",
        f"{visible} rows",
        "severity-donut",
        severity_slices,
        str(visible),
        "cases",
        f"Severity mix: {sev['info']} info, {sev['warn']} warn, {sev['block']} block",
    )
    outcome_card = _donut_card(
        "Pass / fail mix",
        f"{visible} rows",
        "outcome-donut",
        [
            ("Pass", summary["pass"], PALETTE["ok"]),
            ("Fail", summary["fail"], PALETTE["bad"]),
        ],
        pass_pct,
        "pass",
        f"Pass fail mix: {summary['pass']} pass, {summary['fail']} fail",
    )
    charts = (
        '<section class="workbench-charts" aria-label="Filtered charts">'
        f'{_pack_card(summary["packs"], target)}'
        f"{severity_card}"
        f"{outcome_card}"
        "</section>"
    )
    return strip + kpis + charts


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
    chips = (
        f'<span class="detail-chip {escape(verdict)}">{escape(verdict)}</span>'
        f'<span class="detail-chip">{escape(str(detail.get("severity", "")))}</span>'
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
