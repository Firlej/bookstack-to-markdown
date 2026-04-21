from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


# Markdown image: ![alt](url) or ![](url)
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\((?P<url>[^)\s]+)\)")

# HTML image: <img ... src="url" ...> or src='url'
_HTML_IMG = re.compile(r"""<img\b[^>]*\bsrc=(?P<q>["'])(?P<url>.+?)(?P=q)[^>]*>""", re.IGNORECASE)

# Simple markdown link (for internal link rewriting): [text](url)
_MD_LINK = re.compile(r"\[[^\]]+\]\((?P<url>[^)\s]+)\)")


@dataclass(frozen=True)
class UrlRef:
    url: str
    kind: str  # "md_image" | "html_img" | "md_link"


def find_image_urls(markdown: str) -> list[UrlRef]:
    refs: list[UrlRef] = []
    for m in _MD_IMAGE.finditer(markdown):
        refs.append(UrlRef(url=m.group("url"), kind="md_image"))
    for m in _HTML_IMG.finditer(markdown):
        refs.append(UrlRef(url=m.group("url"), kind="html_img"))
    return refs


def find_link_urls(markdown: str) -> list[UrlRef]:
    refs: list[UrlRef] = []
    for m in _MD_LINK.finditer(markdown):
        refs.append(UrlRef(url=m.group("url"), kind="md_link"))
    return refs


def is_same_host(url: str, base_url: str) -> bool:
    try:
        u = urlparse(url)
        b = urlparse(base_url)
        return (u.scheme, u.netloc) == (b.scheme, b.netloc)
    except Exception:
        return False


def normalize_bookstack_image_path(url: str) -> str:
    """
    BookStack stores scaled variants under directories like:
      .../scaled-840-0/<filename>
      .../scaled-1680-/<filename>
    For offline export, prefer original by stripping /scaled-.../ when present.
    """
    # Handle both `scaled-840-0` and `scaled-1680-` style directories.
    return re.sub(r"/scaled-\d+(?:-\d+)?-?/", "/", url)


def to_relative(from_file: Path, to_file: Path) -> str:
    try:
        return to_file.relative_to(from_file.parent).as_posix()
    except Exception:
        import os

        return Path(os.path.relpath(to_file, start=from_file.parent)).as_posix()

