from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from .client import BookStackClient
from .media import download_to_path
from .paths import ensure_unique_path, safe_name
from .rewrite import (
    find_image_urls,
    is_same_host,
    normalize_bookstack_image_path,
)


@dataclass(frozen=True)
class ExportStats:
    shelves: int = 0
    books: int = 0
    pages: int = 0
    images_downloaded: int = 0
    image_failures: int = 0


def _as_int(v: Any) -> int:
    try:
        return int(v)
    except Exception:
        return 0


def _page_url_candidates(base_url: str, page: dict[str, Any]) -> set[str]:
    cands: set[str] = set()
    for k in ("url", "html_url", "link", "path"):
        v = page.get(k)
        if isinstance(v, str) and v:
            cands.add(v)
            if v.startswith("/"):
                cands.add(urljoin(base_url + "/", v.lstrip("/")))
    # Some API payloads include a "slug" and "book_slug" etc; we don't rely on it.
    return cands


def _rewrite_internal_links(
    markdown: str,
    *,
    base_url: str,
    link_style: str,
    url_to_target: dict[str, str],
) -> str:
    if link_style == "keep_absolute":
        return markdown

    def replace(url: str) -> str:
        target = url_to_target.get(url)
        if not target:
            return url
        if link_style == "relative_md":
            return target
        # default: obsidian_wikilink
        title = Path(target).stem
        return f"[[{title}]]"

    # Replace markdown links
    def repl(m: re.Match[str]) -> str:
        url = m.group("url")
        return m.group(0).replace(url, replace(url))

    return re.sub(r"\[[^\]]+\]\((?P<url>[^)\s]+)\)", repl, markdown)


def export_all(
    client: BookStackClient,
    *,
    output_dir: Path,
    assets_dirname: str,
    link_style: str,
    include_drafts: bool = False,
    logger: logging.Logger,
) -> ExportStats:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Discover shelves & their books, to preserve top-level structure.
    shelves = client.list_shelves()
    stats = ExportStats(shelves=len(shelves))
    logger.info("Found %s shelves", len(shelves))

    # Map book_id -> list[shelf_name]
    book_to_shelves: dict[int, list[str]] = {}
    shelf_names_by_id: dict[int, str] = {}
    for sh in shelves:
        sid = _as_int(sh.get("id"))
        shelf_name = safe_name(str(sh.get("name") or sh.get("slug") or f"shelf_{sid}"))
        shelf_names_by_id[sid] = shelf_name

        try:
            full = client.get_shelf(sid)
        except Exception as e:
            logger.warning("Failed to load shelf %s details: %s", sid, e)
            continue

        books = full.get("books") or full.get("data") or []
        if isinstance(books, dict):
            books = books.get("data") or []
        if not isinstance(books, list):
            books = []

        for b in books:
            bid = _as_int(b.get("id"))
            if bid <= 0:
                continue
            book_to_shelves.setdefault(bid, []).append(shelf_name)

    # Fallback for books not on shelves
    unshelved = "Unshelved"

    # Iterate all books (some books may not be present in shelf details due to permissions).
    books = client.list_books()
    stats = ExportStats(shelves=stats.shelves, books=len(books))
    logger.info("Found %s books", len(books))

    # For internal link rewriting we’ll build URL→relative-target map after we know all page file paths.
    url_to_target: dict[str, str] = {}
    page_entries: list[tuple[dict[str, Any], Path, Path]] = []  # (page_json, md_path, assets_dir)

    for book in books:
        book_id = _as_int(book.get("id"))
        book_name = safe_name(str(book.get("name") or book.get("slug") or f"book_{book_id}"))

        shelves_for_book = book_to_shelves.get(book_id) or [unshelved]

        try:
            book_full = client.get_book(book_id)
        except Exception as e:
            logger.error("Failed to load book %s (%s): %s", book_id, book_name, e)
            continue

        contents = book_full.get("contents") or []
        if not isinstance(contents, list):
            contents = []

        for shelf_name in shelves_for_book:
            book_dir = output_dir / shelf_name / book_name
            assets_dir = book_dir / assets_dirname
            assets_dir.mkdir(parents=True, exist_ok=True)

            # BookStack API provides mixed chapter/page items in `contents`.
            chapter_dir_by_id: dict[int, Path] = {}

            for item in contents:
                if not isinstance(item, dict):
                    continue
                if item.get("type") != "chapter":
                    continue
                ch_id = _as_int(item.get("id"))
                ch_name = safe_name(str(item.get("name") or item.get("title") or item.get("slug") or f"chapter_{ch_id}"))
                chapter_dir = book_dir / ch_name
                chapter_dir.mkdir(parents=True, exist_ok=True)
                chapter_dir_by_id[ch_id] = chapter_dir

            for item in contents:
                if not isinstance(item, dict):
                    continue
                if item.get("type") != "page":
                    continue

                # Skip drafts by default (draft URLs/paths differ and often have empty slugs).
                if (not include_drafts) and bool(item.get("draft")):
                    continue

                page_id = _as_int(item.get("id"))
                page_title = safe_name(str(item.get("name") or item.get("title") or item.get("slug") or f"page_{page_id}"))

                ch_id = _as_int(item.get("chapter_id"))
                parent_dir = chapter_dir_by_id.get(ch_id) if ch_id else None
                if parent_dir is None:
                    parent_dir = book_dir

                md_path = ensure_unique_path(parent_dir / f"{page_title}.md")
                page_entries.append((item, md_path, assets_dir))
                for u in _page_url_candidates(client.base_url, item):
                    url_to_target[u] = md_path.relative_to(output_dir).as_posix()

    logger.info("Discovered %s pages to export", len(page_entries))

    # Export pages + images
    pages_exported = 0
    images_downloaded = 0
    image_failures = 0

    for page, md_path, assets_dir in page_entries:
        page_id = _as_int(page.get("id"))
        try:
            md_bytes = client.export_page_markdown(page_id)
        except Exception as e:
            logger.error("Failed to export page %s to markdown: %s", page_id, e)
            continue

        markdown = md_bytes.decode("utf-8", errors="replace")

        # Download & rewrite images
        for ref in find_image_urls(markdown):
            original_ref_url = ref.url
            abs_ref_url = original_ref_url

            # Handle relative /uploads/... links by joining to base_url
            if abs_ref_url.startswith("/"):
                abs_ref_url = urljoin(client.base_url + "/", abs_ref_url.lstrip("/"))

            normalized_url = normalize_bookstack_image_path(abs_ref_url)

            if not is_same_host(normalized_url, client.base_url):
                continue

            parsed = urlparse(normalized_url)
            rel_path = parsed.path.lstrip("/")
            target = assets_dir / rel_path

            try:
                download_to_path(client.session, normalized_url, target)
                images_downloaded += 1

                rel_from_md = Path(target).relative_to(md_path.parent).as_posix()

                # Replace all known representations of this URL:
                # - original markdown ref (could already be relative/local)
                # - absolute ref (possibly scaled)
                # - normalized absolute (original/full-size path)
                # - normalized path-only variant
                candidates = {
                    original_ref_url,
                    abs_ref_url,
                    normalized_url,
                }
                for c in candidates:
                    if c:
                        markdown = markdown.replace(c, rel_from_md)
            except Exception as e:
                image_failures += 1
                logger.warning("Failed to download image for page %s: %s (%s)", page_id, normalized_url, e)

        # Rewrite internal links after we know all targets
        markdown = _rewrite_internal_links(
            markdown,
            base_url=client.base_url,
            link_style=link_style,
            url_to_target=url_to_target,
        )

        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(markdown, encoding="utf-8")
        pages_exported += 1

        if pages_exported % 25 == 0:
            logger.info("Exported %s/%s pages...", pages_exported, len(page_entries))

    logger.info("Export finished: pages=%s images=%s image_failures=%s", pages_exported, images_downloaded, image_failures)
    return ExportStats(
        shelves=stats.shelves,
        books=stats.books,
        pages=pages_exported,
        images_downloaded=images_downloaded,
        image_failures=image_failures,
    )

