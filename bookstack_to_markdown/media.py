from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import requests


@dataclass(frozen=True)
class DownloadResult:
    url: str
    path: Path
    bytes_written: int
    sha256: str


def _sha256_bytes(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def guess_filename_from_url(url: str) -> str:
    p = urlparse(url).path
    name = Path(p).name
    return name or "image"


def download_to_path(session: requests.Session, url: str, target_path: Path) -> DownloadResult:
    target_path.parent.mkdir(parents=True, exist_ok=True)

    resp = session.get(url, timeout=60)
    resp.raise_for_status()
    data = resp.content

    sha = _sha256_bytes(data)
    target_path.write_bytes(data)
    return DownloadResult(url=url, path=target_path, bytes_written=len(data), sha256=sha)

