import logging
import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

from api_client import send_request

API_URL = "https://api.hardcover.app/v1/graphql"
DAYS_BACK = 30
DAYS_AHEAD = 30
PAGE_SIZE = 100
MAX_PAGES = 500  # safety stop, well under the 5,000 requests a day limit
PROJECT_FOLDER = Path(__file__).resolve().parent.parent

QUERY = """
query ($start: date!, $end: date!, $last_id: Int!, $page_size: Int!) {
  books(
    where: {release_date: {_gte: $start, _lte: $end}, id: {_gt: $last_id}}
    order_by: {id: asc}
    limit: $page_size
  ) {
    id
    canonical_id
    title
    subtitle
    slug
    description
    release_date
    release_year
    pages
    rating
    ratings_count
    users_count
    compilation
    cached_contributors
    cached_image
    cached_tags
    editions {
      id
      title
      isbn_10
      isbn_13
      pages
      release_date
      edition_format
      reading_format_id
      users_count
      language { language }
      publisher { name }
    }
  }
}
"""


def fetch_pages(token, start, end, query=QUERY):
    """Return every page of books as the exact text Hardcover sent."""
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "BookRecommender"}
    pages = []
    last_id = 0
    total = 0

    while len(pages) < MAX_PAGES:
        variables = {
            "start": str(start),
            "end": str(end),
            "last_id": last_id,
            "page_size": PAGE_SIZE,
        }
        response = send_request(
            "POST",
            API_URL,
            json={"query": query, "variables": variables},
            headers=headers,
        )
        body = response.json()
        if "errors" in body:
            raise RuntimeError(f"Hardcover rejected the query: {body['errors']}")

        books = body["data"]["books"]
        if not books:
            return pages
        pages.append(response.text)
        total += len(books)
        last_id = books[-1]["id"]
        logging.info("Page %s: %s books so far", len(pages), total)

    logging.warning("Stopped at %s pages, so some books are missing", MAX_PAGES)
    return pages


def save_pages(pages, folder):
    """Replace today's files, so running twice never leaves duplicates."""
    folder.mkdir(parents=True, exist_ok=True)
    for old_file in folder.glob("page_*.json"):
        old_file.unlink()
    for number, text in enumerate(pages, start=1):
        (folder / f"page_{number:03}.json").write_text(text, encoding="utf-8")
    logging.info("Saved %s files to %s", len(pages), folder)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_dotenv()
    token = os.environ["HARDCOVER_TOKEN"].strip().removeprefix("Bearer ").strip()

    today = date.today()
    start = today - timedelta(days=DAYS_BACK)
    end = today + timedelta(days=DAYS_AHEAD)
    logging.info("Getting books released from %s to %s", start, end)

    pages = fetch_pages(token, start, end)
    if not pages:
        raise RuntimeError("Hardcover returned no books, so nothing was saved")
    save_pages(pages, PROJECT_FOLDER / "data" / "raw" / str(today) / "hardcover")


if __name__ == "__main__":
    main()