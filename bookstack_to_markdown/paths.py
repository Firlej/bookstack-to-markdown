from __future__ import annotations

import re
from pathlib import Path


_INVALID_CHARS = re.compile(r"[<>:\"/\\|?*\x00-\x1F]")
_WHITESPACE = re.compile(r"\s+")


def safe_name(name: str, *, fallback: str = "untitled") -> str:
    s = (name or "").strip()
    if not s:
        s = fallback
    s = _INVALID_CHARS.sub("_", s)
    s = _WHITESPACE.sub(" ", s).strip()
    s = s.rstrip(". ")
    return s or fallback


def ensure_unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    parent = path.parent
    for i in range(2, 10000):
        candidate = parent / f"{stem}__{i}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Could not find unique path for {path}")

