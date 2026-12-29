import json
import shutil
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
RAW_FOLDER = PROJECT_FOLDER / "data" / "raw"
SAMPLES = PROJECT_FOLDER / "tests" / "samples"

hardcover_folder = sorted(RAW_FOLDER.glob("*/hardcover"))[-1]
google_folder = sorted(RAW_FOLDER.glob("*/google_books"))[-1]

books = []
for file in sorted(hardcover_folder.glob("page_*.json")):
    books += json.loads(file.read_text(encoding="utf-8"))["data"]["books"]

# Two books Google found and one it didn't
found = sorted(google_folder.glob("*_detail.json"))[:2]
found_isbns = [file.name.removesuffix("_detail.json") for file in found]
missing_isbns = [
    file.name.removesuffix("_search.json")
    for file in sorted(google_folder.glob("*_search.json"))
    if not (google_folder / file.name.replace("_search", "_detail")).exists()
][:1]
google_isbns = found_isbns + missing_isbns

# One real example of each case the cleaning code must handle
cases = {
    "looked up in Google": lambda b: any(e["isbn_13"] in google_isbns for e in b["editions"]),
    "has a rating": lambda b: b["rating"] is not None,
    "no rating": lambda b: b["rating"] is None,
    "no page count": lambda b: not b["pages"],
    "no ISBN": lambda b: not any(e["isbn_13"] for e in b["editions"]),
    "several editions": lambda b: len(b["editions"]) >= 3,
    "has genre tags": lambda b: (b["cached_tags"] or {}).get("Genre"),
    "duplicate": lambda b: b["canonical_id"] is not None,
}
chosen = {}
for name, check in cases.items():
    matches = [b for b in books if check(b)]
    for book in matches[: 3 if name == "looked up in Google" else 1]:
        chosen[book["id"]] = book
    print(f"{name}: {len(matches)} in the full data")

SAMPLES.mkdir(parents=True, exist_ok=True)
text = json.dumps({"data": {"books": list(chosen.values())}}, indent=2, ensure_ascii=False)
(SAMPLES / "hardcover_page.json").write_text(text, encoding="utf-8")
for isbn in google_isbns:
    for file in google_folder.glob(f"{isbn}_*.json"):
        shutil.copy(file, SAMPLES / f"google_{file.name}")

print(f"Saved {len(chosen)} books and {len(google_isbns)} Google lookups to {SAMPLES}")