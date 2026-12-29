import json
from collections import Counter
from pathlib import Path

RAW_FOLDER = Path(__file__).resolve().parent.parent / "data" / "raw"
folder = sorted(RAW_FOLDER.glob("*/hardcover"))[-1]  # the newest day

books = []
for file in sorted(folder.glob("page_*.json")):
    books += json.loads(file.read_text(encoding="utf-8"))["data"]["books"]


def tags(book, group):
    return [tag["tag"] for tag in (book["cached_tags"] or {}).get(group) or []]


def has_isbn(book):
    return any(edition["isbn_13"] for edition in book["editions"])


def languages(book):
    return {e["language"]["language"] for e in book["editions"] if e["language"]}


def report(label, group):
    checks = {
        "no description": lambda b: not b["description"],
        "no page count": lambda b: not b["pages"],
        "no cover": lambda b: not (b["cached_image"] or {}).get("url"),
        "no ISBN-13": lambda b: not has_isbn(b),
        "no genre tags": lambda b: not tags(b, "Genre"),
        "no mood tags": lambda b: not tags(b, "Mood"),
        "no rating": lambda b: b["rating"] is None,
        "fewer than 5 ratings": lambda b: b["ratings_count"] < 5,
        "duplicate of another book": lambda b: b["canonical_id"] is not None,
    }
    print(f"\n{label}: {len(group)} books")
    for name, check in checks.items():
        count = sum(1 for book in group if check(book))
        print(f"  {name:26} {count:5}  {count / max(len(group), 1):.0%}")


english = [b for b in books if "English" in languages(b)]
unknown = [b for b in books if not languages(b)]
gaps = [
    b for b in english
    if has_isbn(b)
    and not (b["description"] and b["pages"] and (b["cached_image"] or {}).get("url"))
]

report("All", books)
report("English", english)
report("English with 5 or more users", [b for b in english if b["users_count"] >= 5])
print("\nNo language listed:", len(unknown))
print("English, has an ISBN, missing description, pages or cover:", len(gaps))

for group in ("Genre", "Mood"):
    counts = Counter(tag for b in english for tag in set(tags(b, group)))
    print(f"\nTop {group} tags:", counts.most_common(20))