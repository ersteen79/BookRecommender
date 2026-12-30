import logging
import re
from datetime import date, timedelta

import pandas as pd

from fill_gaps import fill_gaps, load_google
from merge_editions import load_books, merge_editions
from standardize_genres import standardize_genres

MIN_RATINGS = 10  # fewer than this and the average doesn't tell you much
DAYS_BACK = 30
DAYS_AHEAD = 30


def parse_date(text):
    """Return a real date and how exact it is: day, month, year or unknown."""
    match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", str(text))
    if not match or int(match.group(1)) < 100:  # years like 1 or 6 are mistakes
        return None, "unknown"
    year, month, day = match.groups()
    try:
        value = date(int(year), int(month or 1), int(day or 1))
    except ValueError:  # an impossible date, such as February 30
        return None, "unknown"
    return value, "day" if day else "month" if month else "year"


def choose_date(hardcover_text, year, google_text):
    """Use Hardcover's date, or Google's if Hardcover only knows the year."""
    value, precision = parse_date(hardcover_text)
    if value is None and pd.notna(year):
        value, precision = parse_date(f"{int(year):04}")
    if value and (value.month, value.day) == (1, 1):
        precision = "year"  # January 1 usually means nobody entered the real day

    if precision in ("year", "unknown"):
        google_value, google_precision = parse_date(google_text)
        same_year = value is None or (google_value and google_value.year == value.year)
        if google_precision in ("day", "month") and same_year:
            return google_value, google_precision, "google"
    return value, precision, "hardcover" if value else None


def standardize_dates(table):
    """Replace the text dates with real ones, and note how exact each one is."""
    table = table.copy()
    chosen = [
        choose_date(*texts)
        for texts in zip(table["release_date"], table["release_year"], table["google_date"])
    ]
    values, precisions, sources = zip(*chosen)
    table["release_date"] = pd.Series(values, index=table.index, dtype="object")
    table["release_year"] = pd.array([v.year if v else None for v in values], dtype="Int64")
    table["date_precision"] = precisions
    table["release_date_source"] = pd.Series(sources, index=table.index, dtype="str")
    return table


def label_ratings(table):
    """Mark the books whose average rating comes from too few readers."""
    table = table.copy()
    enough = table["rating"].notna() & (table["ratings_count"] >= MIN_RATINGS)
    table["rating_label"] = enough.map({True: "rated", False: "not enough ratings yet"})
    return table


def show_summary(table):
    logging.info("Dates are exact to the: %s", table["date_precision"].value_counts().to_dict())
    logging.info("Date source: %s", table["release_date_source"].value_counts().to_dict())
    known = table["release_date"].dropna()
    logging.info("Oldest %s, newest %s", known.min(), known.max())

    start = date.today() - timedelta(days=DAYS_BACK)
    end = date.today() + timedelta(days=DAYS_AHEAD)
    is_new = table["release_date"].map(lambda d: isinstance(d, date) and start <= d <= end)
    new = table[is_new]
    logging.info("\nNew releases, %s to %s: %s books", start, end, len(new))
    logging.info("  Exact to the: %s", new["date_precision"].value_counts().to_dict())
    in_genres = new["genres"].map(len) > 0
    logging.info("  %s are in your genres", in_genres.sum())
    unsure = new[new["date_precision"] == "year"].sort_values("users_count", ascending=False)
    logging.info("  Most read with only a year: %s", "; ".join(unsure["title"].head(8)))

    logging.info("\nRating labels: %s", table["rating_label"].value_counts().to_dict())
    logging.info("New releases with enough ratings, for different minimums:")
    for minimum in (5, 10, 20, 50):
        logging.info("  %s or more: %s", minimum, (new["ratings_count"] >= minimum).sum())


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = fill_gaps(merge_editions(load_books()), load_google())
    table = standardize_genres(table)
    show_summary(label_ratings(standardize_dates(table)))


if __name__ == "__main__":
    main()
