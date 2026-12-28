"""Escape dashboard CSS for inclusion in HTML f-strings."""

from __future__ import annotations

from agent_guardrail_evals.dashboard_theme import DASHBOARD_CSS
from agent_guardrail_evals.fonts import font_face_css

_LAYOUT = """
main { max-width: 1120px; margin: 0 auto; padding: 8px 4px 28px; }
.lede { margin: 0 0 16px; color: var(--muted); max-width: 62ch; }
@media (min-width: 421px) {
  .kpis { grid-template-columns: repeat(auto-fit, minmax(86px, 1fr)); }
}
.kpis { margin-bottom: 14px; }
.kpi { padding: 10px 10px 8px; }
.kpi b { display: block; font-size: 22px; font-variant-numeric: tabular-nums; }
.kpi span { color: var(--muted); font-size: 11px; letter-spacing: 0.1em; text-transform: uppercase; }
.kpi.ok b { color: var(--teal); }
.kpi.warn b { color: var(--amber); }
.kpi.block b { color: var(--red); }
.panel {
  padding: 12px 12px 6px;
  margin-bottom: 12px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 0;
}
.gate { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; }
.note { color: var(--muted); font-size: 12px; margin: 14px 0 0; }
.pill.ok { color: var(--citron-ink); background: var(--citron); border-color: #b6d450; }
.pill.warn { color: var(--amber); background: var(--amber-soft); border-color: var(--amber-soft); }
.pill.block { color: #fff6f3; background: var(--red); border-color: var(--red); }
.pill.muted { color: var(--muted); background: transparent; }
@media (max-width: 420px) {
  .kpis { grid-template-columns: 1fr 1fr !important; }
  .operator-close .next, .operator-close .verdict { overflow-wrap: anywhere; }
}
"""


_BENCH = """
main { max-width: 900px; margin: 0 auto; padding: 28px 24px 48px; }
.num { font-variant-numeric: tabular-nums; color: var(--teal); font-weight: 600; }
.spark { width: 40%; }
.bar {
  display: inline-block;
  height: 8px;
  border-radius: 1px;
  background: var(--forest-bright);
}
strong { color: var(--forest); }
"""


def fstring_css() -> str:
    # Interpolated into an f-string; do not double braces here.
    return font_face_css(embed=True) + DASHBOARD_CSS + _LAYOUT


def fstring_css_bench() -> str:
    return font_face_css(embed=True) + DASHBOARD_CSS + _BENCH
