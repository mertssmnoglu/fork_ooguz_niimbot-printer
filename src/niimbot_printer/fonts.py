"""System font discovery (fontconfig) for the font picker."""

from __future__ import annotations

import subprocess

__all__ = ["list_font_families", "resolve_font_file"]

_FONT_EXTS = (".ttf", ".otf", ".ttc")


def _fc(args: list[str]) -> str:
    try:
        r = subprocess.run(["fc-list", *args], capture_output=True, text=True, timeout=10, check=False)
        return r.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def list_font_families() -> list[str]:
    """Sorted unique family names of installed TTF/OTF fonts (empty if no fontconfig)."""
    out = _fc(["--format", "%{family[0]}|%{file}\n"])
    fams: set[str] = set()
    for line in out.splitlines():
        fam, _, path = line.partition("|")
        if fam and path.lower().endswith(_FONT_EXTS):
            fams.add(fam.strip())
    return sorted(fams, key=str.casefold)


def resolve_font_file(family: str, bold: bool = False) -> str | None:
    """Best font file for ``family`` (bold weight if requested), via ``fc-match``."""
    if not family.strip():
        return None
    pattern = family.strip() + (":bold" if bold else "")
    try:
        r = subprocess.run(
            ["fc-match", "-f", "%{family}|%{file}", pattern],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    got_family, _, path = r.stdout.partition("|")
    # fc-match silently substitutes a default; reject if family doesn't match.
    if not path.lower().endswith(_FONT_EXTS):
        return None
    if family.strip().casefold() not in got_family.casefold():
        return None
    return path
