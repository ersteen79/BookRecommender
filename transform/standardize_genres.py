import logging
from collections import Counter

import pandas as pd

from fill_gaps import fill_gaps, load_google
from merge_editions import load_books, merge_editions, simplify

GENRES = [
    "Literary Fiction", "Biographies", "Horror", "Humor", "Contemporary Fiction", "Science Fiction",
]
MIN_SHARE = 0.2  # a tag needs at least 20% of the votes the book's top tag has

# Hardcover's reader tags, in lowercase and without punctuation
HARDCOVER_TAGS = {
    "literary fiction": "Literary Fiction",
    "literary": "Literary Fiction",
    "fiction literary": "Literary Fiction",
    "biography": "Biographies",
    "biographies": "Biographies",
    "autobiography": "Biographies",
    "biography autobiography": "Biographies",
    "biography memoir": "Biographies",
    "biographies memoirs": "Biographies",
    "memoir": "Biographies",
    "memoirs": "Biographies",
    "horror": "Horror",
    "horror fiction": "Horror",
    "horror tales": "Horror",
    "humor": "Humor",
    "humour": "Humor",
    "humorous": "Humor",
    "humorous fiction": "Humor",
    "humorous stories": "Humor",
    "comedy": "Humor",
    "comedy humor": "Humor",
    "satire": "Humor",
    "contemporary": "Contemporary Fiction",
    "contemporary fiction": "Contemporary Fiction",
    "science fiction": "Science Fiction",
    "hard science fiction": "Science Fiction",
    "military science fiction": "Science Fiction",
    "sci fi": "Science Fiction",
    "scifi": "Science Fiction",
    "space opera": "Science Fiction",
    "cyberpunk": "Science Fiction",
}
TOO_BROAD = {"fiction", "nonfiction", "non fiction", "general"}

# How the matching Google categories begin
GOOGLE_CATEGORIES = {
    "Fiction / Literary": "Literary Fiction",
    "Biography & Autobiography": "Biographies",
    "Fiction / Horror": "Horror",
    "Young Adult Fiction / Horror": "Horror",
    "Fiction / Humorous": "Humor",
    "Fiction / Satire": "Humor",
    "Humor": "Humor",
    "Fiction / Science Fiction": "Science Fiction",
    "Young Adult Fiction / Science Fiction": "Science Fiction",
    # Google has no contemporary category, so these everyday-life ones stand in
    "Fiction / Women": "Contemporary Fiction",
    "Fiction / Family Life": "Contemporary Fiction",
    "Fiction / Friendship": "Contemporary Fiction",
    "Fiction / City Life": "Contemporary Fiction",
    "Fiction / Small Town & Rural": "Contemporary Fiction",
}
# A family story set in the past, in space or in a magic kingdom isn't contemporary
NOT_CONTEMPORARY = (
    "Fiction / Historical", "Fiction / Science Fiction", "Fiction / Fantasy", "Fiction / Dystopian",
)


def from_hardcover(tags, min_share=MIN_SHARE):
    """Match reader tags to our genres, ignoring tags that few readers chose."""
    votes = Counter()
    for tag in tags:
        name = simplify(tag["tag"])
        if name not in TOO_BROAD:
            votes[name] += tag["count"]
    if not votes:
        return set()
    needed = max(votes.values()) * min_share
    return {
        HARDCOVER_TAGS[name]
        for name, count in votes.items()
        if name in HARDCOVER_TAGS and count >= needed
    }


def from_google(categories):
    """Match Google's categories to our genres."""
    genres = {
        genre
        for category in categories
        for start, genre in GOOGLE_CATEGORIES.items()
        if category == start or category.startswith(start + " /")
    }
    if any(category.startswith(NOT_CONTEMPORARY) for category in categories):
        genres.discard("Contemporary Fiction")
    return genres


def standardize_genres(table):
    """Add our genres to each book, and note which source they came from."""
    table = table.copy()
    genres, sources = [], []
    for tags, categories in zip(table["genre_tags"], table["google_categories"]):
        found = {"hardcover": from_hardcover(tags), "google": from_google(categories)}
        genres.append(sorted(found["hardcover"] | found["google"]))
        sources.append("+".join(name for name, result in found.items() if result) or None)
    table["genres"] = genres
    table["genres_source"] = pd.Series(sources, index=table.index, dtype="str")
    return table


def show_summary(table):
    matched = table["genres"].map(len) > 0
    no_information = (table["genre_tags"].map(len) == 0) & (table["google_categories"].map(len) == 0)
    logging.info("%s books are in at least one of your genres", matched.sum())
    logging.info("  %s are only in other genres", (~matched & ~no_information).sum())
    logging.info("  %s have no genre information yet", no_information.sum())
    logging.info("Source: %s", table["genres_source"].value_counts().to_dict())

    logging.info("\nBooks per genre, and the five with the most readers:")
    for genre in GENRES:
        books = table[[genre in genres for genres in table["genres"]]]
        top = books.sort_values("users_count", ascending=False)["title"].head(5)
        logging.info("  %s, %s books: %s", genre, len(books), "; ".join(top))

    logging.info("\nHardcover matches if a tag needed a different share of the votes:")
    for share in (0, 0.1, 0.2, 0.3, 0.5):
        counts = Counter(g for tags in table["genre_tags"] for g in from_hardcover(tags, share))
        logging.info("  %3.0f%%: %s", share * 100, {genre: counts[genre] for genre in GENRES})

    # Similar tags we aren't using, in case one of them should count
    hints = ("litera", "biograph", "memoir", "horror", "humo", "comed", "contemporary", "science fi", "sci fi")
    unused = Counter(
        tag["tag"]
        for tags in table["genre_tags"]
        for tag in tags
        if simplify(tag["tag"]) not in HARDCOVER_TAGS
        and any(hint in simplify(tag["tag"]) for hint in hints)
    )
    logging.info("\nSimilar tags not used: %s", unused.most_common(25))


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = fill_gaps(merge_editions(load_books()), load_google())
    show_summary(standardize_genres(table))


if __name__ == "__main__":
    main()
