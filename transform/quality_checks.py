import logging
from datetime import date

import pandas as pd

from standardize_genres import GENRES

MAX_PAGES = 10_000
MAX_YEARS_AHEAD = 5
MIN_SIZE = 0.9  # a new table should have at least 90% of the books the last one had


def blank_impossible_values(table):
    """Empty any page count or rating that can't be real, and list the books."""
    table = table.copy()
    bad_pages = ~table["pages"].between(1, MAX_PAGES) & table["pages"].notna()
    bad_ratings = ~table["rating"].between(0, 5) & table["rating"].notna()
    for name, bad in (("pages", bad_pages), ("rating", bad_ratings)):
        logging.info("%s impossible values blanked in %s", bad.sum(), name)
        for row in table[bad].head(10).itertuples():
            logging.info("  %s: %s", row.title, getattr(row, name))
    table.loc[bad_pages, ["pages", "pages_source"]] = pd.NA
    table.loc[bad_ratings, "rating"] = None
    return table


def find_problems(table, last_size=0):
    """Return a list of problems. An empty list means the table is safe to save."""
    years = table["release_year"]
    genres = table["genres"].explode().dropna()
    checks = {
        "books with a repeated book_id": table["book_id"].duplicated().sum(),
        "books with a repeated ISBN": table["isbn_13"].dropna().duplicated().sum(),
        "books with no title": (table["title"].fillna("").str.strip() == "").sum(),
        "impossible page counts": (~table["pages"].dropna().between(1, MAX_PAGES)).sum(),
        "ratings outside 0 to 5": (~table["rating"].dropna().between(0, 5)).sum(),
        "genres not on your list": (~genres.isin(GENRES)).sum(),
        "release years too far ahead": (years > date.today().year + MAX_YEARS_AHEAD).sum(),
    }
    problems = [f"{count} {name}" for name, count in checks.items() if count]
    if table.empty or len(table) < last_size * MIN_SIZE:
        problems.append(f"only {len(table)} books, but the last table had {last_size}")
    logging.info("%s checks run, %s problems found", len(checks) + 1, len(problems))
    return problems


def show_unusual(table):
    """List values that are possible but worth a look. These don't stop the save."""
    by_pages = table.dropna(subset=["pages"]).sort_values("pages")
    for label, rows in (("Shortest", by_pages.head(5)), ("Longest", by_pages.tail(5))):
        logging.info("%s: %s", label, "; ".join(f"{r.title} ({r.pages})" for r in rows.itertuples()))
    logging.info("Under 20 pages: %s books", (by_pages["pages"] < 20).sum())

    no_date = table[table["release_date"].isna()]
    logging.info("No release date: %s books, such as %s", len(no_date), "; ".join(no_date["title"].head(5)))
    old = table[table["release_year"] < 1400].sort_values("release_year")
    logging.info("Released before 1400: %s books", len(old))
    logging.info("  %s", "; ".join(f"{r.title} ({r.release_year})" for r in old.head(8).itertuples()))
