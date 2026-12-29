import json
import logging
import os
from collections import Counter
from datetime import date, timedelta

from dotenv import load_dotenv

from extract_hardcover import DAYS_BACK, PROJECT_FOLDER, fetch_pages, save_pages

MIN_RATINGS = 50  # enough ratings for the average to mean something

QUERY = """
query ($start: date!, $end: date!, $last_id: Int!, $page_size: Int!) {
  books(
    where: {
      release_date: {_gte: $start, _lte: $end}
      id: {_gt: $last_id}
      ratings_count: {_gte: MIN_RATINGS}
      canonical_id: {_is_null: true}
    }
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
    editions(
      where: {isbn_13: {_is_null: false}, language: {code2: {_eq: "en"}}}
      order_by: {users_count: desc}
      limit: 5
    ) {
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
""".replace("MIN_RATINGS", str(MIN_RATINGS))


def show_summary(pages):
    """Count what the finder will have to work with."""
    books = []
    for text in pages:
        books += json.loads(text)["data"]["books"]

    english = [b for b in books if b["editions"]]
    genres = Counter()
    no_genre = 0
    for book in english:
        tags = {t["tag"] for t in (book["cached_tags"] or {}).get("Genre") or []}
        genres.update(tags)
        no_genre += not tags

    logging.info("%s books, %s with an English edition and ISBN", len(books), len(english))
    logging.info("  %s of those have no genre tags", no_genre)
    logging.info("  %s of those have no page count", sum(1 for b in english if not b["pages"]))
    logging.info("  %s of those are rated 4 or higher", sum(1 for b in english if (b["rating"] or 0) >= 4))
    logging.info("Top genre tags: %s", genres.most_common(40))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_dotenv()
    token = os.environ["HARDCOVER_TOKEN"].strip().removeprefix("Bearer ").strip()

    today = date.today()
    start = date.min  # no earliest date, so classics are included
    end = today - timedelta(days=DAYS_BACK + 1)  # the day before new releases begin
    logging.info("Getting books released up to %s with %s+ ratings", end, MIN_RATINGS)

    pages = fetch_pages(token, start, end, QUERY)
    if not pages:
        raise RuntimeError("Hardcover returned no books, so nothing was saved")
    save_pages(pages, PROJECT_FOLDER / "data" / "raw" / str(today) / "hardcover_older")
    show_summary(pages)


if __name__ == "__main__":
    main()