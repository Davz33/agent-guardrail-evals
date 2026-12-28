"""Console stylesheet for the live Shiny workbench (CSS on disk)."""

from __future__ import annotations

from pathlib import Path

from agent_guardrail_evals.fonts import font_face_css

_HERE = Path(__file__).parent
_CSS_FILES = ("console_theme.css", "console_panels.css")


def _body_css() -> str:
    return "\n".join((_HERE / name).read_text(encoding="utf-8") for name in _CSS_FILES)


# Fonts come from fonts.py so the Shiny console and static reports share faces.
CONSOLE_CSS = font_face_css(embed=False) + "\n" + _body_css()
