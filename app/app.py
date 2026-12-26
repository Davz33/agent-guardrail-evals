from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
from shiny import reactive, render
from shiny import ui as core_ui
from shiny.express import input, ui

from agent_guardrail_evals.dashboard_theme import DASHBOARD_CSS
from agent_guardrail_evals.workbench import (
    case_detail,
    eval_report,
    filter_results,
    pack_names,
    pick_selected_row,
    result_rows,
    rows_to_csv,
    rows_to_json,
)
from agent_guardrail_evals.workbench_charts import render_case_detail, render_overview

ui.page_opts(title="Guardrail eval console", fillable=False)
ui.tags.style(DASHBOARD_CSS)
ui.tags.style(
    ".shiny-page, .bslib-page-sidebar, .bslib-sidebar-layout { background: var(--canvas); color: var(--text); }"
    "h1, h2, h3, p, label, .form-label { color: var(--text); }"
)

REPORT = eval_report()
ROWS = result_rows(REPORT, cases_path=ROOT / "fixtures" / "cases.jsonl")
PACKS = ["all", *pack_names(ROWS)]
GATE = "blocked" if int(REPORT.get("block") or 0) else "clear"

with ui.layout_sidebar():
    with ui.sidebar(title="Eval filters"):
        ui.input_select("pack", "Policy pack", PACKS)
        ui.input_select("severity", "Severity", ["all", "info", "warn", "block"])
        ui.input_select("outcome", "Outcome", ["all", "pass", "fail"])
        ui.input_text("search", "Search cases", placeholder="id, prompt, tool, rule")
        ui.input_numeric("target", "Pass target (%)", value=80, min=0, max=100, step=5)
        ui.input_action_button("reset", "Reset filters")
        ui.input_checkbox("show_prompt", "Show prompt column", value=False)
        ui.markdown(
            "InjecAgent frames tool-agent risk as direct harm and data theft. "
            "This console scores labelled cases; it does not call a live model."
        )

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
            query=input.search() or "",
        )

    @reactive.calc
    def target_rate() -> float | None:
        try:
            value = float(input.target())
        except (TypeError, ValueError):
            return None
        return max(0.0, min(1.0, value / 100.0))

    @reactive.effect
    @reactive.event(input.reset)
    def _reset_filters() -> None:
        ui.update_select("pack", selected="all")
        ui.update_select("severity", selected="all")
        ui.update_select("outcome", selected="all")
        ui.update_text("search", value="")
        ui.update_numeric("target", value=80)

    @render.ui
    def overview() -> ui.HTML:
        rows = filtered()
        return ui.HTML(
            render_overview(
                rows,
                total_cases=len(ROWS),
                pack=input.pack(),
                severity=input.severity(),
                outcome=input.outcome(),
                query=input.search() or "",
                target=target_rate(),
            )
        )

    with ui.div(class_="detail-layout"):
        with ui.div(class_="detail-main"):
            core_ui.output_data_frame("case_table")
            with ui.div(class_="download-row"):

                @render.download_button(filename="eval-cases.csv", label="Download cases")
                def download_cases():
                    yield rows_to_csv(filtered())

                @render.download_button(filename="eval-cases.json", label="Download JSON")
                def download_cases_json():
                    yield rows_to_json(filtered())

        with ui.div(class_="detail-side"):
            core_ui.output_ui("detail")

    @render.data_frame
    def case_table():
        rows = filtered()
        if not rows:
            return render.DataGrid(pd.DataFrame({"note": ["No cases match these filters."]}))
        columns = [
            "id",
            "pack",
            "decision",
            "expected",
            "severity",
            "pass",
            "tool",
            "rule",
        ]
        if input.show_prompt():
            columns.append("prompt")
        slim = {key: [row[key] for row in rows] for key in columns}
        return render.DataGrid(
            pd.DataFrame(slim),
            filters=True,
            height="460px",
            selection_mode="row",
        )

    @render.ui
    def detail() -> ui.HTML:
        rows = filtered()
        selection = input.case_table_cell_selection() or {}
        selected = selection.get("rows", []) if isinstance(selection, dict) else []
        view_rows = input.case_table_data_view_rows() or []
        index = pick_selected_row(
            rows,
            list(view_rows) if view_rows else [],
            list(selected) if selected else [],
        )
        return ui.HTML(
            render_case_detail(case_detail(rows[index] if index is not None else None))
        )
