import os
from datetime import date, timedelta

import requests
from dotenv import load_dotenv

load_dotenv()
token = os.environ["HARDCOVER_TOKEN"].strip().removeprefix("Bearer ").strip()

query = """
query ($start: date!, $end: date!) {
  books(
    where: {release_date: {_gte: $start, _lte: $end}}
    order_by: {users_count: desc}
    limit: 5
  ) {
    title
    release_date
    pages
    rating
    users_count
  }
}
"""
today = date.today()
dates = {
    "start": str(today - timedelta(days=30)),
    "end": str(today + timedelta(days=30)),
}

response = requests.post(
    "https://api.hardcover.app/v1/graphql",
    json={"query": query, "variables": dates},
    headers={"Authorization": f"Bearer {token}", "User-Agent": "BookRecommender"},
    timeout=30,
)
print("Status:", response.status_code)
if response.ok and "data" in response.json():
    for book in response.json()["data"]["books"]:
        print(book)
else:
    print(response.text[:500])