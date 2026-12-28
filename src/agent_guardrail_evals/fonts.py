"""Self-hosted font faces shared by the console and the static HTML reports.

The Cloudflare container runs with network egress off, so the browser can never
reach Google Fonts there. Fonts live under app/www/fonts and are embedded as
data URIs in static reports so those files render offline too.
"""

from __future__ import annotations

import base64
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = REPO_ROOT / "app" / "www" / "fonts"

# (family, weight range, file)
FACES = (
    ("Bricolage Grotesque", "400 800", "bricolage-grotesque-latin.woff2"),
    ("Spline Sans", "400 700", "spline-sans-latin.woff2"),
    ("Spline Sans Mono", "400 600", "spline-sans-mono-latin.woff2"),
)


def font_face_css(embed: bool = False) -> str:
    """@font-face rules. embed=True inlines the woff2 bytes as data URIs."""
    rules = []
    for family, weight, filename in FACES:
        path = FONT_DIR / filename
        if not path.is_file():
            continue
        if embed:
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            src = f"url(data:font/woff2;base64,{data})"
        else:
            src = f'url("/fonts/{filename}")'
        rules.append(
            "@font-face { "
            f'font-family: "{family}"; src: {src} format("woff2"); '
            f"font-weight: {weight}; font-style: normal; font-display: swap; }}"
        )
    return "\n".join(rules)


def has_local_fonts() -> bool:
    return all((FONT_DIR / filename).is_file() for _, _, filename in FACES)
