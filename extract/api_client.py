import logging
import time

import requests

PAUSE_SECONDS = 1.1  # keeps us under 60 requests a minute
MAX_TRIES = 5
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}


def send_request(method, url, **kwargs):
    """Send one request, retrying problems that are likely to be temporary."""
    for attempt in range(1, MAX_TRIES + 1):
        time.sleep(PAUSE_SECONDS)
        wait = 2**attempt  # 2, 4, 8, then 16 seconds
        try:
            response = requests.request(method, url, timeout=60, **kwargs)
        except (requests.ConnectionError, requests.Timeout) as error:
            problem = type(error).__name__
        else:
            if response.status_code not in RETRY_STATUSES:
                response.raise_for_status()
                return response
            problem = f"status {response.status_code}"
            retry_after = response.headers.get("Retry-After", "")
            if retry_after.isdigit():
                wait = max(wait, int(retry_after))

        if attempt < MAX_TRIES:
            logging.warning("%s, trying again in %s seconds", problem, wait)
            time.sleep(wait)

    raise RuntimeError(f"Gave up after {MAX_TRIES} tries: {problem}")