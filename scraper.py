"""
Book catalogue scraper — portfolio demo.

Scrapes the full catalogue from books.toscrape.com (a public sandbox built for
scraping practice — fully legal to scrape) and exports clean, structured data.

Demonstrates the skills clients pay for:
  - Pagination handling (walks all 50 catalogue pages)
  - Robust extraction with graceful fallbacks
  - Polite crawling (delay + retry/backoff)
  - Clean structured output (CSV + JSON)
  - Logging + a summary report

Usage:
    python scraper.py                 # scrape everything -> ./output/
    python scraper.py --max-pages 3   # quick test on first 3 pages
    python scraper.py --delay 0.5     # custom politeness delay (seconds)

Author: <tu nombre> — freelance web scraping
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://books.toscrape.com/"
CATALOGUE_URL = "https://books.toscrape.com/catalogue/page-{}.html"

# Maps the textual star rating on the site to an integer 1-5.
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("book-scraper")


@dataclass
class Book:
    """One row of the scraped dataset."""

    title: str
    price_gbp: float
    rating: int
    in_stock: bool
    availability: str
    product_url: str
    image_url: str


def make_session() -> requests.Session:
    """A session with a real User-Agent and sane defaults."""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    return session


def fetch(session: requests.Session, url: str, *, retries: int = 3) -> requests.Response | None:
    """GET with retry + exponential backoff. Returns None if the page is gone."""
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, timeout=15)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            wait = 2 ** attempt
            log.warning("fetch failed (%s/%s) %s — retrying in %ss: %s",
                        attempt, retries, url, wait, exc)
            time.sleep(wait)
    log.error("giving up on %s after %s retries", url, retries)
    return None


def parse_price(raw: str) -> float:
    """'£51.77' -> 51.77 ; tolerant of stray non-breaking spaces / symbols."""
    cleaned = "".join(ch for ch in raw if ch.isdigit() or ch == ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_book(article, page_url: str) -> Book:
    """Extract one <article class="product_pod"> into a Book."""
    link = article.h3.a
    title = link.get("title", "").strip()
    product_url = urljoin(page_url, link.get("href", ""))

    price_raw = article.select_one(".price_color")
    price_gbp = parse_price(price_raw.get_text()) if price_raw else 0.0

    rating_tag = article.select_one("p.star-rating")
    rating_word = ""
    if rating_tag:
        # class is e.g. ["star-rating", "Three"]
        rating_word = next((c for c in rating_tag.get("class", []) if c in RATING_MAP), "")
    rating = RATING_MAP.get(rating_word, 0)

    availability_tag = article.select_one(".availability")
    availability = availability_tag.get_text(strip=True) if availability_tag else ""
    in_stock = "in stock" in availability.lower()

    img = article.select_one("img")
    image_url = urljoin(page_url, img.get("src", "")) if img else ""

    return Book(
        title=title,
        price_gbp=price_gbp,
        rating=rating,
        in_stock=in_stock,
        availability=availability,
        product_url=product_url,
        image_url=image_url,
    )


def scrape(max_pages: int | None, delay: float) -> list[Book]:
    """Walk catalogue pages until a 404 (or max_pages) and collect every book."""
    session = make_session()
    books: list[Book] = []
    page = 1

    while True:
        if max_pages is not None and page > max_pages:
            break

        url = CATALOGUE_URL.format(page)
        resp = fetch(session, url)
        if resp is None:  # 404 -> no more pages
            log.info("no page %s — reached end of catalogue", page)
            break

        soup = BeautifulSoup(resp.text, "lxml")
        articles = soup.select("article.product_pod")
        if not articles:
            log.info("page %s had no products — stopping", page)
            break

        for article in articles:
            books.append(parse_book(article, url))

        log.info("page %-2s  ->  %s books (total %s)", page, len(articles), len(books))
        page += 1
        time.sleep(delay)  # be polite

    return books


def export(books: list[Book], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = [asdict(b) for b in books]

    csv_path = out_dir / "books.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(Book.__dataclass_fields__))
        writer.writeheader()
        writer.writerows(rows)

    json_path = out_dir / "books.json"
    json_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    log.info("wrote %s and %s", csv_path, json_path)


def summarise(books: list[Book]) -> None:
    if not books:
        log.warning("no books scraped")
        return
    prices = [b.price_gbp for b in books]
    in_stock = sum(b.in_stock for b in books)
    avg_rating = sum(b.rating for b in books) / len(books)
    log.info("=" * 48)
    log.info("SUMMARY")
    log.info("  books scraped : %s", len(books))
    log.info("  in stock      : %s", in_stock)
    log.info("  price range   : £%.2f – £%.2f", min(prices), max(prices))
    log.info("  avg price     : £%.2f", sum(prices) / len(prices))
    log.info("  avg rating    : %.2f / 5", avg_rating)
    log.info("=" * 48)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scrape books.toscrape.com")
    parser.add_argument("--max-pages", type=int, default=None,
                        help="limit number of catalogue pages (default: all)")
    parser.add_argument("--delay", type=float, default=0.3,
                        help="seconds to wait between pages (default: 0.3)")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "output",
                        help="output directory")
    args = parser.parse_args(argv)

    started = time.time()
    log.info("starting scrape of %s", BASE_URL)
    books = scrape(args.max_pages, args.delay)
    export(books, args.out)
    summarise(books)
    log.info("done in %.1fs", time.time() - started)
    return 0


if __name__ == "__main__":
    sys.exit(main())
