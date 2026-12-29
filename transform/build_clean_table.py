import logging
import sys
from pathlib import Path

import pandas as pd

from dates_and_ratings import label_ratings, standardize_dates
from fill_gaps import fill_gaps, load_google
from merge_editions import load_books, merge_editions
from quality_checks import blank_impossible_values, find_problems, show_unusual
from standardize_genres import standardize_genres

CLEAN_FILE = Path(__file__).resolve().parent.parent / "data" / "clean" / "books.parquet"
WORKING_COLUMNS = ["genre_tags", "google_categories", "google_date"]  # only needed while cleaning


def build_table():
    """Run every cleaning step in order."""
    table = merge_editions(load_books())
    table = fill_gaps(table, load_google())
    table = standardize_genres(table)
    table = standardize_dates(table)
    table = blank_impossible_values(table)
    table = label_ratings(table)
    return table.drop(columns=WORKING_COLUMNS)


def save_table(table):
    """Write to a temporary file first, so a crash can't damage the last good table."""
    CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = CLEAN_FILE.with_suffix(".tmp")
    table.to_parquet(temporary, index=False)
    temporary.replace(CLEAN_FILE)


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = build_table()

    logging.info("")
    show_unusual(table)
    last_size = len(pd.read_parquet(CLEAN_FILE, columns=["book_id"])) if CLEAN_FILE.exists() else 0
    problems = find_problems(table, last_size)
    if problems:
        for problem in problems:
            logging.error("PROBLEM: %s", problem)
        sys.exit("Nothing was saved. The last good table is still in place.")

    save_table(table)
    saved = pd.read_parquet(CLEAN_FILE)
    size = CLEAN_FILE.stat().st_size / 1_000_000
    logging.info("Saved %s books and %s columns to %s (%.1f MB)", *saved.shape, CLEAN_FILE, size)


if __name__ == "__main__":
    main()
