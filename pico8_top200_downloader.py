#!/usr/bin/env python3
"""Download the top 200 PICO-8 carts from nerdyteachers.com."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import List, Optional
from urllib.parse import urljoin
from urllib.request import Request, urlopen

TOP200_URL = "https://nerdyteachers.com/PICO-8/Games/Top200/"
DEFAULT_OUTPUT_DIR = "downloads"
DEFAULT_DELAY = 0.3

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0 Safari/537.36"
)


@dataclass
class GameCard:
    rank: int
    title: str
    page_url: str


class Top200Parser(HTMLParser):
    """Parse NerdyTeachers Top 200 page and extract game cards."""

    def __init__(self) -> None:
        super().__init__()
        self.cards: List[GameCard] = []
        self._in_card = False
        self._card_depth = 0
        self._current_card: dict[str, Optional[str]] | None = None
        self._capture_field: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: List[tuple[str, str]]) -> None:
        attrs_dict = dict(attrs)
        if tag == "div":
            class_value = attrs_dict.get("class", "")
            class_tokens = set(class_value.split())
            if (
                not self._in_card
                and "card" in class_tokens
                and "text-center" in class_tokens
                and "text-white" in class_tokens
            ):
                self._in_card = True
                self._card_depth = 1
                self._current_card = {"rank": None, "title": None, "link": None}
                self._capture_field = None
                return
            if self._in_card:
                self._card_depth += 1
        if not self._in_card or self._current_card is None:
            return
        if tag in ("h5", "h3"):
            self._capture_field = tag
        elif tag == "a":
            href = attrs_dict.get("href")
            if (
                href
                and "pid=" in href
                and self._current_card.get("link") is None
            ):
                clean_href = re.sub(r"\s+", "", href)
                self._current_card["link"] = clean_href

    def handle_endtag(self, tag: str) -> None:
        if not self._in_card or self._current_card is None:
            return
        if tag in ("h5", "h3"):
            self._capture_field = None
        if tag == "div":
            self._card_depth -= 1
            if self._card_depth == 0:
                rank_str = self._current_card.get("rank")
                title = self._current_card.get("title")
                link = self._current_card.get("link")
                if rank_str and title and link:
                    try:
                        rank = int(rank_str)
                    except ValueError:
                        pass
                    else:
                        absolute_link = (
                            link
                            if link.startswith("http")
                            else urljoin(TOP200_URL, link)
                        )
                        self.cards.append(
                            GameCard(rank=rank, title=title, page_url=absolute_link)
                        )
                self._in_card = False
                self._current_card = None
                self._capture_field = None

    def handle_data(self, data: str) -> None:
        if not self._in_card or self._current_card is None or not self._capture_field:
            return
        text = data.strip()
        if not text:
            return
        if self._capture_field == "h5":
            self._current_card["rank"] = text.lstrip("#").strip()
        elif self._capture_field == "h3":
            existing = self._current_card.get("title")
            self._current_card["title"] = (
                f"{existing} {text}".strip() if existing else text
            )


def fetch_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected status {response.status} for {url}")
        return response.read()


def parse_top200(html_bytes: bytes) -> List[GameCard]:
    parser = Top200Parser()
    parser.feed(html_bytes.decode("utf-8", errors="replace"))
    return sorted(parser.cards, key=lambda card: card.rank)


def extract_cart_url(page_html: str, base_url: str) -> Optional[str]:
    match = re.search(r'href="([^"]+\.p8\.png)"', page_html, flags=re.IGNORECASE)
    if not match:
        return None
    href = match.group(1)
    return href if href.startswith("http") else urljoin(base_url, href)


def sanitize_filename(name: str) -> str:
    name = re.sub(r"[<>:\"/\\\\|?*]", "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = name.rstrip(".")
    return name or "cart"


def download_file(url: str, dest_path: str) -> None:
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request) as response, open(dest_path, "wb") as out_file:
        shutil.copyfileobj(response, out_file)


def cli_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download the NerdyTeachers Top 200 PICO-8 carts."
    )
    parser.add_argument(
        "-o",
        "--output",
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory to store carts (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only download the first N carts (useful for testing).",
    )
    parser.add_argument(
        "--rank",
        type=int,
        action="append",
        dest="ranks",
        help="Download only the game at the given rank (can be used multiple times).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help=f"Delay in seconds between downloads (default: {DEFAULT_DELAY}).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing cart files.",
    )
    parser.add_argument(
        "--no-rank-prefix",
        action="store_true",
        help="Do not prefix filenames with the ranking number.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = cli_args(argv)
    print(f"Fetching Top 200 list from {TOP200_URL}...")
    try:
        top_html = fetch_bytes(TOP200_URL)
    except Exception as exc:
        print(f"Failed to fetch Top 200 page: {exc}", file=sys.stderr)
        return 1
    cards = parse_top200(top_html)
    if not cards:
        print("No cards were parsed from the Top 200 page.", file=sys.stderr)
        return 1

    if args.ranks:
        rank_set = {rank for rank in args.ranks if rank and rank > 0}
        cards = [card for card in cards if card.rank in rank_set]
        missing = sorted(rank_set - {card.rank for card in cards})
        if missing:
            print(
                f"Warning: unable to find ranks {', '.join(str(r) for r in missing)} "
                "on the Top 200 page.",
                file=sys.stderr,
            )
    if args.limit is not None and args.limit > 0:
        cards = cards[: args.limit]

    print(f"Found {len(cards)} games. Saving to '{args.output}'.")
    os.makedirs(args.output, exist_ok=True)

    errors = 0
    for card in cards:
        filename_root = (
            sanitize_filename(card.title)
            if args.no_rank_prefix
            else sanitize_filename(f"{card.rank:03d} - {card.title}")
        )
        if not filename_root:  # safety net
            filename_root = "cart"
        safe_title = filename_root
        dest_file = os.path.join(args.output, f"{safe_title}.p8.png")
        if not args.force and os.path.exists(dest_file):
            print(f"[skip] #{card.rank:03d} {card.title} (already downloaded)")
            continue
        try:
            page_html = fetch_bytes(card.page_url).decode("utf-8", errors="replace")
        except Exception as exc:
            errors += 1
            print(
                f"[error] Failed to fetch game page #{card.rank:03d} ({card.title}): {exc}",
                file=sys.stderr,
            )
            continue
        cart_url = extract_cart_url(page_html, card.page_url)
        if not cart_url:
            errors += 1
            print(
                f"[error] Cart link not found for #{card.rank:03d} ({card.title})",
                file=sys.stderr,
            )
            continue
        try:
            download_file(cart_url, dest_file)
            print(f"[ok] #{card.rank:03d} {card.title} -> {dest_file}")
            if args.delay > 0:
                time.sleep(args.delay)
        except Exception as exc:
            errors += 1
            print(
                f"[error] Failed to download cart for #{card.rank:03d} ({card.title}): {exc}",
                file=sys.stderr,
            )

    if errors:
        print(f"Completed with {errors} errors.", file=sys.stderr)
        return 1
    print("All requested carts downloaded successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
