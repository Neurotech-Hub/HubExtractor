#!/usr/bin/env python3
"""Redact secrets commonly scraped into out/ (e.g. Mapbox tokens in Jetpack maps)."""

from __future__ import annotations

import re
from pathlib import Path

# Mapbox access tokens (public pk. and secret sk.)
MAPBOX_TOKEN_RE = re.compile(r"(pk|sk)\.eyJ[A-Za-z0-9._\-]{10,}")
MAPBOX_ATTR_RE = re.compile(
    r'(data-api-key=["\'])(?:pk|sk)\.eyJ[^"\']+(["\'])',
    re.IGNORECASE,
)


def scrub_text(text: str) -> str:
    text = MAPBOX_ATTR_RE.sub(r"\1REDACTED\2", text)
    text = MAPBOX_TOKEN_RE.sub(r"\1.REDACTED", text)
    return text


def scrub_tree(root: Path) -> list[str]:
    changed: list[str] = []
    if not root.exists():
        return changed
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".html", ".json", ".txt", ".js", ".css", ".md"}:
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        new = scrub_text(raw)
        if new != raw:
            path.write_text(new, encoding="utf-8")
            changed.append(str(path))
    return changed


if __name__ == "__main__":
    roots = [Path("out"), Path("docs")]
    all_changed = []
    for root in roots:
        all_changed.extend(scrub_tree(root))
    print(f"scrubbed {len(all_changed)} file(s)")
    for p in all_changed:
        print(f"  {p}")
