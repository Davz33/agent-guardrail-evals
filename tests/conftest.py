"""Keep `python -m agent_guardrail_evals` imports working in child processes."""

from __future__ import annotations

import os
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

_existing = os.environ.get("PYTHONPATH", "")
_parts = [part for part in _existing.split(os.pathsep) if part]
if str(SRC) not in _parts:
    os.environ["PYTHONPATH"] = os.pathsep.join([str(SRC), *_parts])
