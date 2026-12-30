import json
import logging
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median_high

import pandas as pd

RAW_FOLDER = Path(__file__).resolve().parent.parent / "data" / "raw"
SHORT_BOOK = 50  # a page count under this gets checked against the editions
AUDIOBOOK = 2  # Hardcover's reading_format_id: 1 print, 2 audiobook, 4 ebook
FORMAT_ORDER = {1: 0, 4: 1}  # prefer print, then ebook, then anything else


def load_books():
    """Read the newest new-release files and the newest older-book files."""
    folders = []
    for name in ("hardcover", "hardcover_older"):
        found = sorted(RAW_FOLDER.glob(f"*/{name}"))
        if not found:
            raise FileNotFoundError(f"No {name} folder in {RAW_FOLDER}")
        folders.append(found[-1])
    folders.sort(key=lambda folder: folder.parent.name)  # oldest download first

    books = {}
    for folder in folders:
        logging.info("Reading %s from %s", folder.name, folder.parent.name)
        for file in sorted(folder.glob("page_*.json")):
            for book in json.loads(file.read_text(encoding="utf-8"))["data"]["books"]:
                books[book["id"]] = book  # a newer download replaces an older one
    return list(books.values())


def get_authors(book):
    """List the authors, leaving out narrators, translators and so on."""
    people = [c for c in book["cached_contributors"] or [] if c.get("author")]
    authors = [c for c in people if c.get("contribution") in (None, "", "Author")]
    return list(dict.fromkeys(c["author"]["name"] for c in authors or people[:1]))


def simplify(text):
    """Ignore capitals and punctuation when comparing titles and names."""
    return re.sub(r"\W+", " ", (text or "").casefold()).strip()


def match_key(book):
    """Records with the same key are treated as the same book."""
    title = simplify(book["title"])
    authors = get_authors(book)
    if not title or not authors or title.startswith("untitled"):
        return book["id"]  # not enough to go on, so it only matches itself
    return title, simplify(authors[0])


def combine_records(books):
    """Turn repeated records into one, keeping the editions from all of them."""
    originals = {b["id"]: b for b in books if b["canonical_id"] is None}
    groups = defaultdict(list)
    for book in originals.values():
        groups[match_key(book)].append(book)

    # Hardcover marks known duplicates with the id of the original
    marked = [b for b in books if b["canonical_id"] is not None]
    for book in marked:
        original = originals.get(book["canonical_id"])
        if original:
            groups[match_key(original)].append(book)

    combined = []
    for group in groups.values():
        # The original with the most readers supplies the title, rating and so on
        main = max(group, key=lambda b: (b["canonical_id"] is None, b["users_count"]))
        editions = {e["id"]: e for b in group for e in b["editions"]}
        merged = [b for b in group if b["canonical_id"] is None]

        # Use the earliest release date, so a reissue doesn't look like a new book
        dated = [b for b in merged if b["release_date"]]
        first = min(dated, key=lambda b: b["release_date"]) if dated else main
        combined.append({
            **main,
            "release_date": first["release_date"],
            "release_year": first["release_year"],
            "editions": list(editions.values()),
        })
        if len(merged) > 1:
            details = [(b["subtitle"], b["release_year"], b["pages"]) for b in merged]
            logging.debug("  Merged %s: %s", main["title"], details)

    logging.info("%s records marked as duplicates by Hardcover", len(marked))
    logging.info(
        "%s more with the same title and author", len(originals) - len(combined)
    )
    return combined


def get_language(edition):
    return (edition["language"] or {}).get("language")


def edition_order(edition):
    """Sort print before ebook, then by number of readers."""
    return FORMAT_ORDER.get(edition["reading_format_id"], 2), -edition["users_count"]


def choose_pages(book_pages, edition_pages):
    """Use the book's page count, unless it's tiny and its editions say otherwise."""
    if not edition_pages:
        return book_pages
    typical = median_high(edition_pages)
    if not book_pages or (book_pages < SHORT_BOOK and typical > book_pages):
        return typical
    return book_pages


def make_row(book):
    """Build one row from a book and its editions, or None if it isn't usable."""
    english = [e for e in book["editions"] if get_language(e) == "English"]
    unknown = [e for e in book["editions"] if not get_language(e)]
    editions = sorted(english or unknown, key=edition_order)
    if not editions:
        return None

    isbns = [e["isbn_13"] for e in editions if e["isbn_13"]]
    pages = [e["pages"] for e in editions if e["pages"] and e["reading_format_id"] != AUDIOBOOK]
    tags = (book["cached_tags"] or {}).get("Genre") or []
    return {
        "book_id": book["id"],
        "title": book["title"],
        "subtitle": book["subtitle"],
        "authors": get_authors(book),
        "slug": book["slug"],
        "description": book["description"],
        "release_date": book["release_date"],
        "release_year": book["release_year"],
        "pages": choose_pages(book["pages"], pages),
        "cover_url": (book["cached_image"] or {}).get("url"),
        "rating": book["rating"],
        "ratings_count": book["ratings_count"],
        "users_count": book["users_count"],
        "is_compilation": book["compilation"],
        "language": "English" if english else "unknown",
        "isbn_13": isbns[0] if isbns else None,  # the edition to buy
        "all_isbns": isbns,  # used to find the book in the Google files
        "edition_count": len(editions),
        "genre_tags": [{"tag": t["tag"], "count": t["count"]} for t in tags],
    }


def merge_editions(books):
    """Return a table with one row per book."""
    combined = combine_records(books)
    rows = [row for row in map(make_row, combined) if row]
    logging.info("%s dropped, with no English edition we can use", len(combined) - len(rows))
    table = pd.DataFrame(rows)
    table["pages"] = table["pages"].astype("Int64")  # whole numbers, blanks allowed
    return table


def show_summary(table):
    logging.info("%s books, one row each", len(table))
    logging.info("  %s have more than one edition", (table["edition_count"] > 1).sum())
    logging.info("  %s have no ISBN", table["isbn_13"].isna().sum())
    logging.info("  %s have no page count", table["pages"].isna().sum())
    logging.info("  %s have no language listed", (table["language"] == "unknown").sum())

    # Same title and author but a different subtitle: these need a human look
    keys = [
        (simplify(title), simplify(authors[0]) if authors else "")
        for title, authors in zip(table["title"], table["authors"])
    ]
    counts = Counter(keys)
    repeated = table[[counts[key] > 1 for key in keys]].sort_values("title")
    shared = table["isbn_13"].dropna().duplicated(keep=False).sum()
    logging.info("%s rows share an ISBN with another row", shared)
    logging.info("%s rows might still be repeats. The first 20:", len(repeated))
    for row in repeated.head(20).fillna({"subtitle": "(no subtitle)"}).itertuples():
        logging.info("  %s | %s | %s", row.title, row.subtitle, ", ".join(row.authors))


def main():
    logging.basicConfig(level=logging.DEBUG, format="%(message)s")
    books = load_books()
    logging.info("%s records loaded", len(books))
    show_summary(merge_editions(books))


if __name__ == "__main__":
    main()
