import html
import json
import logging
import re

import pandas as pd

from merge_editions import RAW_FOLDER, load_books, merge_editions

FIELDS = ("description", "pages", "cover_url")
COVER_LINK = (
    "https://books.google.com/books/content?id={}&printsec=frontcover&img=1&zoom=1&source=gbs_api"
)


def clean_text(text):
    """Remove web page code such as <b> and <p>, but keep the paragraph breaks."""
    if not isinstance(text, str):
        return None
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", text)
    text = re.sub(r"</?[a-zA-Z][^>]*>", "", text)
    text = html.unescape(text).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n\n", text).strip()
    return text or None


def load_google():
    """Read the Google files from every day, by ISBN. The newest file wins."""
    looked_up = {
        file.name.removesuffix("_search.json")
        for file in RAW_FOLDER.glob("*/google_books/*_search.json")
    }
    google = {}
    for file in sorted(RAW_FOLDER.glob("*/google_books/*_detail.json")):  # oldest day first
        volume = json.loads(file.read_text(encoding="utf-8"))
        info = volume["volumeInfo"]
        if info.get("language") != "en":
            continue
        google[file.name.removesuffix("_detail.json")] = {
            "description": clean_text(info.get("description")),
            "pages": info.get("printedPageCount") or info.get("pageCount") or None,
            "cover_url": COVER_LINK.format(volume["id"]) if info.get("imageLinks") else None,
            "categories": info.get("categories") or [],
            "published": info.get("publishedDate"),
        }
    logging.info("%s ISBNs looked up in Google, %s usable", len(looked_up), len(google))
    return google


def fill_gaps(table, google):
    """Fill blanks from Google and note where each value came from."""
    table = table.copy()
    table["description"] = table["description"].map(clean_text)
    matches = [
        next((google[isbn] for isbn in isbns if isbn in google), {})
        for isbns in table["all_isbns"]
    ]
    logging.info("%s books matched to a Google record", sum(1 for m in matches if m))

    for field in FIELDS:
        from_hardcover = table[field].notna()
        values = [match.get(field) for match in matches]
        extra = pd.Series(values, index=table.index, dtype=table[field].dtype)
        table[field] = table[field].fillna(extra)

        source = from_hardcover.map({True: "hardcover", False: "google"})
        table[f"{field}_source"] = source.where(table[field].notna())  # blank if still missing

    # Kept for the genre and date steps
    table["google_categories"] = [match.get("categories", []) for match in matches]
    table["google_date"] = [match.get("published") for match in matches]
    return table


def show_summary(table):
    for field in FIELDS:
        counts = table[f"{field}_source"].value_counts()
        logging.info(
            "  %-12s %6s from Hardcover, %5s from Google, %5s still missing",
            field,
            counts.get("hardcover", 0),
            counts.get("google", 0),
            table[field].isna().sum(),
        )
    has_tags = table["genre_tags"].map(len) > 0
    has_categories = table["google_categories"].map(len) > 0
    logging.info("  %s books have no Hardcover genre tags", (~has_tags).sum())
    logging.info("  %s of those have Google categories", (~has_tags & has_categories).sum())

    logging.info("Three descriptions from Google, to check they read well:")
    for row in table[table["description_source"] == "google"].head(3).itertuples():
        logging.info("  %s: %s", row.title, row.description[:150].replace("\n", " "))


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = merge_editions(load_books())
    show_summary(fill_gaps(table, load_google()))


if __name__ == "__main__":
    main()
