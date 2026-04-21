from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable

import requests


@dataclass(frozen=True)
class ApiError(RuntimeError):
    method: str
    url: str
    status_code: int
    body_preview: str

    def __str__(self) -> str:
        return (
            f"{self.method} {self.url} -> {self.status_code}\n"
            f"{self.body_preview}".rstrip()
        )


class BookStackClient:
    def __init__(self, base_url: str, token_id: str, token_secret: str, *, timeout_s: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Token {token_id}:{token_secret}",
                "Accept": "application/json",
                "User-Agent": "bookstack-to-markdown/0.1",
            }
        )

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def get_json(self, path: str, *, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self._url(path)
        resp = self.session.get(url, params=params, timeout=self.timeout_s)
        if resp.status_code >= 400:
            raise ApiError("GET", url, resp.status_code, resp.text[:2000])
        try:
            return resp.json()
        except json.JSONDecodeError:
            raise ApiError("GET", url, resp.status_code, resp.text[:2000])

    def get_bytes(self, path: str, *, params: dict[str, Any] | None = None, accept: str | None = None) -> bytes:
        url = self._url(path)
        headers = {}
        if accept:
            headers["Accept"] = accept
        resp = self.session.get(url, params=params, headers=headers, timeout=self.timeout_s)
        if resp.status_code >= 400:
            raise ApiError("GET", url, resp.status_code, resp.text[:2000])
        return resp.content

    def paged(self, path: str, *, count: int = 100, extra_params: dict[str, Any] | None = None) -> Iterable[dict[str, Any]]:
        offset = 0
        total = None
        params = dict(extra_params or {})
        while total is None or offset < total:
            params.update({"count": count, "offset": offset})
            data = self.get_json(path, params=params)
            total = int(data.get("total") or 0)
            for item in (data.get("data") or []):
                yield item
            offset += count

    # Convenience endpoints
    def list_shelves(self) -> list[dict[str, Any]]:
        return list(self.paged("api/shelves"))

    def get_shelf(self, shelf_id: int) -> dict[str, Any]:
        return self.get_json(f"api/shelves/{shelf_id}")

    def list_books(self) -> list[dict[str, Any]]:
        return list(self.paged("api/books"))

    def get_book(self, book_id: int) -> dict[str, Any]:
        return self.get_json(f"api/books/{book_id}")

    def get_chapter(self, chapter_id: int) -> dict[str, Any]:
        return self.get_json(f"api/chapters/{chapter_id}")

    def export_page_markdown(self, page_id: int) -> bytes:
        # Returns raw markdown bytes
        return self.get_bytes(f"api/pages/{page_id}/export/markdown", accept="text/markdown, text/plain, */*")

