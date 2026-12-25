"""Find bundled fixture files beside the package or in the checkout."""

from __future__ import annotations

from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent


def _search_roots() -> tuple[Path, ...]:
    roots = (
        _PACKAGE_DIR,
        _PACKAGE_DIR.parent,
        _PACKAGE_DIR.parent.parent,
        Path.cwd(),
    )
    unique: list[Path] = []
    for root in roots:
        if root not in unique:
            unique.append(root)
    return tuple(unique)


def asset_path(relative: str | Path) -> Path:
    rel = Path(relative)
    if rel.is_absolute():
        return rel
    roots = _search_roots()
    for root in roots:
        candidate = root / rel
        if candidate.is_file():
            return candidate
    for root in roots:
        if (root / "fixtures").is_dir():
            return root / rel
    return roots[1] / rel
