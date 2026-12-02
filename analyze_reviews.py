"""Deduplicate Steam pages, clean Chinese text, and score with SnowNLP."""
import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from opencc import OpenCC
from snownlp import SnowNLP

FIELDS = ["review_id", "date_utc", "recommended", "sentiment_score", "text_length"]
LONG_REVIEW_CHARS = 300  # Project heuristic, not a SnowNLP setting.


def read_reviews(folder):
    paths = sorted(folder.glob("page_*.json"))
    if not paths:
        raise ValueError(f"No Steam pages in {folder}; run collect_reviews.py first")
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        for review in record["body"]["response"].get("reviews", []):
            yield review


def clean_text(text, converter):
    text = converter.convert(str(text or ""))
    text = re.sub(r"https?://\S+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def score_text(text):
    # The ordinary SnowNLP call is enough for a short review.
    if len(text) <= LONG_REVIEW_CHARS:
        return SnowNLP(text).sentiments
    # For a long review, score every part instead of truncating its ending.
    parts = [part[i:i + LONG_REVIEW_CHARS] for part in re.split(r"[。！？!?\n]+", text)
             for i in range(0, len(part), LONG_REVIEW_CHARS)
             if part[i:i + LONG_REVIEW_CHARS].strip()]
    if not parts:
        raise ValueError("Empty text")
    return sum(SnowNLP(part).sentiments * len(part) for part in parts) / sum(map(len, parts))


def analyze(source, destination, since=None):
    converter = OpenCC("t2s")
    seen = set()
    stats = {"raw": 0, "duplicate": 0, "before_since": 0, "non_chinese": 0,
             "empty_text": 0, "invalid": 0, "scored": 0}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        for review in read_reviews(source):
            stats["raw"] += 1
            review_id = str(review.get("recommendationid") or "").strip()
            if not review_id or review.get("voted_up") not in (True, False):
                stats["invalid"] += 1
                continue
            if review_id in seen:
                stats["duplicate"] += 1
                continue
            seen.add(review_id)
            if review.get("language") != "schinese":
                stats["non_chinese"] += 1
                continue
            try:
                date = datetime.fromtimestamp(int(review["timestamp_created"]), timezone.utc).date()
            except (KeyError, TypeError, ValueError, OverflowError):
                stats["invalid"] += 1
                continue
            if since and date < since:
                stats["before_since"] += 1
                continue
            text = clean_text(review.get("review"), converter)
            if not text:
                stats["empty_text"] += 1
                continue
            writer.writerow({"review_id": review_id, "date_utc": date.isoformat(),
                             "recommended": int(review["voted_up"]),
                             "sentiment_score": round(score_text(text), 6),
                             "text_length": len(text)})
            stats["scored"] += 1
    stats_path = destination.with_name("quality_summary.json")
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Scored {stats['scored']} reviews; private output: {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/review_scores.csv"))
    parser.add_argument("--since", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date())
    args = parser.parse_args()
    analyze(args.input, args.output, args.since)


if __name__ == "__main__":
    main()
