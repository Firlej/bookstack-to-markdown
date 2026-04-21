from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .client import ApiError, BookStackClient
from .exporter import export_all


def _setup_logger() -> logging.Logger:
    logger = logging.getLogger("bookstack_to_markdown")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    return logger


def api_smoke_test(client: BookStackClient, logger: logging.Logger) -> None:
    logger.info("API smoke test: GET /api/shelves")
    data = client.get_json("api/shelves", params={"count": 1, "offset": 0})
    logger.info("API smoke test OK (shelves total=%s)", data.get("total"))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bookstack-to-markdown")
    p.add_argument("--base_url", required=True, help="BookStack base URL, e.g. https://bookstack.example.com")
    p.add_argument("--token_id", required=True, help="BookStack API token id")
    p.add_argument("--token_secret", required=True, help="BookStack API token secret")
    p.add_argument("--output_dir", default="./bookstack", help="Output directory for exported markdown tree")
    p.add_argument(
        "--link_style",
        default="obsidian_wikilink",
        choices=["obsidian_wikilink", "relative_md", "keep_absolute"],
        help="How to rewrite internal BookStack links",
    )
    p.add_argument("--assets_dirname", default="_assets", help="Assets directory name created per book")
    p.add_argument(
        "--include_drafts",
        action="store_true",
        help="Include draft pages (default: skip drafts)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logger = _setup_logger()
    logger.info("Starting export")
    logger.info("base_url=%s output_dir=%s link_style=%s", args.base_url, args.output_dir, args.link_style)

    client = BookStackClient(args.base_url, args.token_id, args.token_secret)

    try:
        api_smoke_test(client, logger)
    except ApiError as e:
        # Do not print secrets. ApiError doesn't include them.
        logger.error("API smoke test failed:\n%s", e)
        return 2
    except Exception as e:
        logger.error("API smoke test failed: %s", e)
        return 2

    # Export run
    try:
        stats = export_all(
            client,
            output_dir=Path(args.output_dir),
            assets_dirname=args.assets_dirname,
            link_style=args.link_style,
            include_drafts=bool(args.include_drafts),
            logger=logger,
        )
        logger.info(
            "Done. shelves=%s books=%s pages=%s images_downloaded=%s image_failures=%s",
            stats.shelves,
            stats.books,
            stats.pages,
            stats.images_downloaded,
            stats.image_failures,
        )
        return 0
    except Exception as e:
        logger.exception("Export failed: %s", e)
        return 1

