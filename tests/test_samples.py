import json
from pathlib import Path

from pandas.plotting import table

from merge_editions import merge_editions

SAMPLES = Path(__file__).parent / "samples"


def load_sample_books():
    text = (SAMPLES / "hardcover_page.json").read_text(encoding="utf-8")
    return json.loads(text)["data"]["books"]


def test_marked_duplicate_is_removed():
    table = merge_editions(load_sample_books())
    assert len(table) == 6 


def test_no_book_appears_twice():
    table = merge_editions(load_sample_books())
    assert table["book_id"].is_unique