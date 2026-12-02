"""Download recent Stardew Valley Simplified Chinese reviews page by page.

The response files contain user-written text and are ignored by Git.
"""
import argparse
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path

import requests

API = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
APP_ID = 413150
QUERY = {
    "appid": APP_ID,
    "languages": ["schinese"],
    "filter": 1,  # Recent: needed for a bounded time window.
    "review_type": 0,  # All recommendation types.
    "purchase_type": 1,  # All purchase types.
    "filter_offtopic_activity": False,
    "num_per_page": 100,
}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def get_page(session, cursor, retries=3):
    query = {**QUERY, "cursor": cursor}
    for attempt in range(retries):
        try:
            response = session.get(API, params={"input_json": json.dumps(query)}, timeout=30)
            if response.status_code == 429:
                if attempt == retries - 1:
                    response.raise_for_status()
                wait = response.headers.get("Retry-After", "30")
                try:
                    seconds = min(max(float(wait), 1), 300)
                except ValueError:
                    seconds = 30
                time.sleep(seconds)
                continue
            response.raise_for_status()
            body = response.json()
            payload = body.get("response")
            if not isinstance(payload, dict) or not isinstance(payload.get("reviews", []), list):
                raise ValueError("Unexpected Steam response structure")
            return body
        except (requests.Timeout, requests.ConnectionError):
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Request retries exhausted")


def collect(folder, max_pages, since, delay):
    folder.mkdir(parents=True, exist_ok=True)
    query_path = folder / "query.json"
    settings = {"query": QUERY, "since": since.isoformat() if since else None}
    if query_path.exists():
        if json.loads(query_path.read_text(encoding="utf-8")) != settings:
            raise ValueError("This folder belongs to another query; choose a new --output")
    else:
        save_json(query_path, settings)

    pages = sorted(folder.glob("page_*.json"))
    cursor = "*"
    for index, path in enumerate(pages, 1):
        record = json.loads(path.read_text(encoding="utf-8"))
        if path.name != f"page_{index:06d}.json" or record["request_cursor"] != cursor:
            raise ValueError(f"Broken saved page sequence at {path.name}")
        cursor = record["next_cursor"]
        if record.get("stop_reason"):
            print(f"Previous run already stopped: {record['stop_reason']}")
            return
    if len(pages) >= max_pages:
        print(f"Already have {len(pages)} pages; raise --max-pages to continue")
        return

    with requests.Session() as session:
        session.headers["User-Agent"] = "stardew-review-sentiment/1.0 (educational analysis)"
        for number in range(len(pages) + 1, max_pages + 1):
            body = get_page(session, cursor)
            payload = body["response"]
            reviews = payload.get("reviews", [])
            next_cursor = payload.get("cursor")
            stop_reason = None
            if not reviews:
                stop_reason = "empty page"
            elif since:
                timestamps = [r.get("timestamp_created") for r in reviews]
                valid = [t for t in timestamps if isinstance(t, (int, float))]
                if valid and min(valid) < datetime.combine(since, datetime.min.time(), timezone.utc).timestamp():
                    stop_reason = "reached since date"
            if not stop_reason and (not next_cursor or next_cursor == cursor):
                stop_reason = "missing or unchanged cursor"
            save_json(folder / f"page_{number:06d}.json", {
                "request_cursor": cursor,
                "next_cursor": next_cursor,
                "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                "stop_reason": stop_reason,
                "body": body,
            })
            print(f"page {number}: {len(reviews)} reviews; {stop_reason or 'continue'}", flush=True)
            if stop_reason:
                break
            cursor = next_cursor
            if number < max_pages:
                time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/raw"))
    parser.add_argument("--max-pages", type=int, default=2)
    parser.add_argument("--since", type=date.fromisoformat, help="UTC review date, YYYY-MM-DD")
    parser.add_argument("--delay", type=float, default=2.0)
    args = parser.parse_args()
    if args.max_pages < 1 or args.delay < 0:
        parser.error("--max-pages must be positive and --delay must be nonnegative")
    collect(args.output, args.max_pages, args.since, args.delay)


if __name__ == "__main__":
    main()
