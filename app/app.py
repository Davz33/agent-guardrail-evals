from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shiny import reactive, render
from shiny.express import input, ui

from agent_guardrail_evals.console_theme import CONSOLE_CSS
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
from agent_guardrail_evals.workbench_table import display_frame, grid_styles, ordered_rows

ui.page_opts(window_title="Guardrail eval console", lang="en")
ui.tags.style(CONSOLE_CSS)
ui.tags.style(
    ".shiny-page, .bslib-sidebar-layout { background: transparent; color: var(--text); }"
)


def _count(value: str, rows: list[dict[str, str]], key: str | None = None) -> str:
    """Select label with its live count so the filter desk reads before any click."""
    n = len(rows) if key is None else sum(1 for row in rows if row.get(key) == value)
    return f"{value} ({n})"


REPORT = eval_report()
ROWS = result_rows(REPORT, cases_path=ROOT / "fixtures" / "cases.jsonl")
PACKS = ["all", *pack_names(ROWS)]

MASTHEAD = (
    '<header class="console-masthead">'
    "<div>"
    '<div class="console-eyebrow">Guardrail evals · labelled tool-call cases</div>'
    "<h1>Agent guardrail eval console</h1>"
    '<p class="masthead-note">Each case asks a local policy to allow or refuse a tool call. '
    "No live model runs here. Warned does not fail the process; blocked does.</p>"
    "</div>"
    '<div class="masthead-stamp"><b>golden set</b>'
    f"{REPORT['cases']} cases · {len(PACKS) - 1} packs<br>fixtures/cases.jsonl</div>"
    "</header>"
)

with ui.layout_sidebar(fillable=False, fill=False):
    with ui.sidebar(title="Eval filters"):
        ui.input_select(
            "pack",
            "Policy pack",
            {"all": _count("all", ROWS), **{name: _count(name, ROWS, "pack") for name in PACKS[1:]}},
        )
        ui.input_select(
            "severity",
            "Severity",
            {"all": _count("all", ROWS), **{level: _count(level, ROWS, "severity") for level in ("info", "warn", "block")}},
        )
        ui.input_select(
            "outcome",
            "Outcome",
            {
                "all": _count("all", ROWS),
                "pass": f"pass ({sum(row['pass'] == 'yes' for row in ROWS)})",
                "fail": f"fail ({sum(row['pass'] == 'no' for row in ROWS)})",
            },
        )
        ui.input_text("search", "Search cases", placeholder="id, prompt, tool, rule")
        ui.input_numeric("target", "Pass target (%)", value=80, min=0, max=100, step=5)
        ui.input_action_button("reset", "Reset filters")
        ui.input_switch("show_prompt", "Show prompt column", value=False)
        ui.markdown(
            "InjecAgent frames tool-agent risk as direct harm and data theft. "
            "This console scores labelled cases; it does not call a live model."
        )

    ui.HTML(MASTHEAD)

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
        ui.update_switch("show_prompt", value=False)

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
            ui.HTML(
                '<div class="table-head"><h2>Case results</h2>'
                '<span>worst first · click a row for detail</span></div>'
            )

            @render.data_frame
            def case_table():
                rows = ordered_rows(filtered())
                frame = display_frame(rows, bool(input.show_prompt()))
                return render.DataGrid(
                    frame,
                    filters=True,
                    height="480px",
                    selection_mode="row",
                    styles=grid_styles(frame),
                )

            with ui.div(class_="download-row"):

                @render.download_button(filename="eval-cases.csv", label="Download cases")
                def download_cases():
                    yield rows_to_csv(filtered())

                @render.download_button(filename="eval-cases.json", label="Download JSON")
                def download_cases_json():
                    yield rows_to_json(filtered())

                ui.HTML('<span class="download-hint">CSV or JSON of the filtered rows</span>')

        with ui.div(class_="detail-side"):

            @render.ui
            def detail() -> ui.HTML:
                rows = ordered_rows(filtered())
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
