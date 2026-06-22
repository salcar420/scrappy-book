# Book Catalogue Scraper

A clean, production-style web scraper that extracts a full product catalogue
(1,000 items across 50 paginated pages) and exports it to **CSV** and **JSON**.

Built as a portfolio demo against [books.toscrape.com](https://books.toscrape.com) —
a public sandbox designed for scraping practice, so it's fully legal to scrape.

---

## What it does

For every product it extracts:

| Field | Example |
|-------|---------|
| `title` | `A Light in the Attic` |
| `price_gbp` | `51.77` |
| `rating` | `3` (parsed from star classes, 1–5) |
| `in_stock` | `true` |
| `availability` | `In stock` |
| `product_url` | full absolute URL |
| `image_url` | full absolute URL |

It walks the pagination automatically until it hits a 404, so it adapts if the
catalogue grows or shrinks.

## Why it's built this way (what clients pay for)

- **Pagination handling** — discovers and follows all pages, no hardcoded count.
- **Resilience** — retry with exponential backoff; a flaky request doesn't kill the run.
- **Polite crawling** — real User-Agent + configurable delay between requests.
- **Graceful parsing** — every field has a fallback, so one weird product won't crash it.
- **Clean output** — typed records (`dataclass`) → CSV + JSON, ready for a DB or a spreadsheet.
- **Observability** — per-page logging and a summary report (count, price range, averages).

## Quick start

```bash
pip install -r requirements.txt

python scraper.py                 # scrape everything -> ./output/
python scraper.py --max-pages 3   # quick test on the first 3 pages
python scraper.py --delay 0.5     # custom politeness delay (seconds)
```

Output lands in `./output/books.csv` and `./output/books.json`.

## Sample run

```
page 50  ->  20 books (total 1000)
no page 51 — reached end of catalogue
================================================
SUMMARY
  books scraped : 1000
  in stock      : 1000
  price range   : £10.00 – £59.99
  avg price     : £35.07
  avg rating    : 2.92 / 5
================================================
done in 26.4s
```

## Tech

Python 3 · `requests` · `BeautifulSoup` (lxml parser). No browser needed because the
target is server-rendered. For JavaScript-heavy sites the same structure swaps in
Playwright for the fetch step — happy to demo that on request.

## Adapting to another site

The scraper is structured so only two functions change per target:
`parse_book()` (the per-item selectors) and the catalogue URL pattern. Everything
else — sessions, retries, export, logging — is reusable.

---

*Portfolio piece — available for freelance web scraping / data extraction work.*
