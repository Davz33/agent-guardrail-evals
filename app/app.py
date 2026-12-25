from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
from shiny import reactive, render
from shiny.express import input, ui

from agent_guardrail_evals.dashboard_theme import DASHBOARD_CSS
from agent_guardrail_evals.workbench import (
    eval_report,
    filter_results,
    pack_names,
    result_rows,
    rows_to_csv,
)
from agent_guardrail_evals.workbench_charts import render_overview

ui.page_opts(title="Guardrail eval console", fillable=False)
ui.tags.style(DASHBOARD_CSS)
ui.tags.style(
    ".shiny-page, .bslib-page-sidebar, .bslib-sidebar-layout { background: var(--canvas); color: var(--text); }"
    "h1, h2, h3, p, label, .form-label { color: var(--text); }"
)

REPORT = eval_report()
ROWS = result_rows(REPORT)
PACKS = ["all", *pack_names(ROWS)]
GATE = "blocked" if int(REPORT.get("block") or 0) else "clear"

with ui.layout_sidebar():
    with ui.sidebar(title="Eval filters"):
        ui.input_select("pack", "Policy pack", PACKS)
        ui.input_select("severity", "Severity", ["all", "info", "warn", "block"])
        ui.input_select("outcome", "Outcome", ["all", "pass", "fail"])
        ui.markdown(
            "InjecAgent frames tool-agent risk as direct harm and data theft. "
            "This console scores labelled cases; it does not call a live model."
        )

        @render.download_button(filename="eval-cases.csv", label="Download cases")
        def download_cases():
            yield rows_to_csv(filtered())

    ui.h2("Agent guardrail eval console")
    ui.p(
        f"Gate {GATE}. {REPORT['cases']} cases, pass {REPORT['pass']}, fail {REPORT['fail']}, "
        f"block {REPORT['block']}, warn {REPORT['warn']}. "
        "Warned does not fail the process; blocked does."
    )

    @reactive.calc
    def filtered() -> list[dict[str, str]]:
        return filter_results(
            ROWS,
            pack=input.pack(),
            severity=input.severity(),
            outcome=input.outcome(),
        )

    @render.ui
    def overview():
        rows = filtered()
        return ui.HTML(
            render_overview(
                rows,
                total_cases=len(ROWS),
                pack=input.pack(),
                severity=input.severity(),
                outcome=input.outcome(),
            )
        )

    @render.data_frame
    def case_table():
        rows = filtered()
        if not rows:
            return render.DataGrid(
                pd.DataFrame({"note": ["No cases match these pack, severity, and outcome filters."]})
            )
        slim = [
            {
                "id": row["id"],
                "pack": row["pack"],
                "decision": row["decision"],
                "expected": row["expected"],
                "severity": row["severity"],
                "pass": row["pass"],
                "tool": row["tool"],
            }
            for row in rows
        ]
        return render.DataGrid(pd.DataFrame(slim), filters=True, height="480px")
