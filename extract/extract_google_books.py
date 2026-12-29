import argparse
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

from api_client import send_request

API_URL = "https://www.googleapis.com/books/v1/volumes"
MAX_REQUESTS = 900  # per day, to stay under Google's usual limit of 1,000
RECHECK_DAYS = 7  # look a book up again after a week, in case Google has more
RAW_FOLDER = Path(__file__).resolve().parent.parent / "data" / "raw"


def load_books():
    """Read the newest Hardcover files."""
    folder = sorted(RAW_FOLDER.glob("*/hardcover"))[-1]
    books = []
    for file in sorted(folder.glob("page_*.json")):
        books += json.loads(file.read_text(encoding="utf-8"))["data"]["books"]
    return books


def has_gap(book):
    genres = (book["cached_tags"] or {}).get("Genre")
    cover = (book["cached_image"] or {}).get("url")
    return not (book["description"] and book["pages"] and cover and genres)


def pick_isbn(book):
    """Choose the ISBN of the most popular English edition."""
    editions = [
        e for e in book["editions"]
        if e["isbn_13"] and e["language"] and e["language"]["language"] == "English"
    ]
    if not editions:
        return None
    return max(editions, key=lambda e: e["users_count"])["isbn_13"]


def recently_checked():
    """List the ISBNs already looked up in the last week."""
    oldest = str(date.today() - timedelta(days=RECHECK_DAYS - 1))
    return {
        file.name.removesuffix("_search.json")
        for file in RAW_FOLDER.glob("*/google_books/*_search.json")
        if file.parent.parent.name >= oldest
    }


def find_match(search, isbn):
    """Return the search result that really has this ISBN."""
    for item in search.get("items", []):
        for number in item["volumeInfo"].get("industryIdentifiers", []):
            if number["identifier"] == isbn:
                return item
    return None


def look_up(isbn, headers, folder):
    """Search by ISBN, then get the full record, which has detailed genres."""
    search = send_request(
        "GET", API_URL, params={"q": f"isbn:{isbn}", "country": "US"}, headers=headers
    )
    match = find_match(search.json(), isbn)
    info = None
    if match:
        detail = send_request(
            "GET", f"{API_URL}/{match['id']}", params={"country": "US"}, headers=headers
        )
        info = detail.json()["volumeInfo"]
        (folder / f"{isbn}_detail.json").write_text(detail.text, encoding="utf-8")
    (folder / f"{isbn}_search.json").write_text(search.text, encoding="utf-8")
    return info


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="look up only this many books")
    limit = parser.parse_args().limit

    load_dotenv()
    # The key goes in a header, not the URL, so it can't show up in an error message
    headers = {"X-goog-api-key": os.environ["GOOGLE_BOOKS_API_KEY"].strip()}

    checked = recently_checked()
    books = [b for b in load_books() if b["canonical_id"] is None and has_gap(b)]
    books.sort(key=lambda b: b["users_count"], reverse=True)  # most popular first
    isbns = list(dict.fromkeys(pick_isbn(b) for b in books))
    waiting = [isbn for isbn in isbns if isbn and isbn not in checked]
    logging.info("%s books with gaps are waiting to be looked up", len(waiting))

    folder = RAW_FOLDER / str(date.today()) / "google_books"
    folder.mkdir(parents=True, exist_ok=True)
    found = []
    done = 0
    failures_in_a_row = 0

    for isbn in waiting[:limit]:
        if len(list(folder.glob("*.json"))) + 2 > MAX_REQUESTS:
            logging.info("Reached today's request limit, the rest can wait")
            break
        try:
            info = look_up(isbn, headers, folder)
        except (RuntimeError, requests.HTTPError) as error:
            logging.warning("Skipped %s: %s", isbn, error)
            failures_in_a_row += 1
            if failures_in_a_row == 3:
                logging.error("Three failures in a row, so stopping")
                break
            continue
        failures_in_a_row = 0
        done += 1
        if info:
            found.append(info)
        if done % 25 == 0:
            logging.info("%s looked up, %s found", done, len(found))

    logging.info("Finished: %s looked up, %s found by Google", done, len(found))
    for field in ("description", "pageCount", "imageLinks", "categories"):
        logging.info("  %s have %s", sum(1 for i in found if i.get(field)), field)
    for info in found[:10]:
        logging.info("  %s: %s", info["title"], info.get("categories"))


if __name__ == "__main__":
    main()