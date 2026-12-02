"""Create private, human-labeling worksheets from local Steam pages and scores."""
import argparse
import csv
import random
from pathlib import Path

from opencc import OpenCC
from snownlp import SnowNLP

from analyze_reviews import clean_text, read_reviews

FIELDS = ["review_id", "sample_reason", "review_text", "recommended", "direct_score",
          "segmented_score", "manual_label", "reason"]


def reservoir_add(sample, item, seen, limit, rng):
    if len(sample) < limit:
        sample.append(item)
    else:
        index = rng.randrange(seen)
        if index < limit:
            sample[index] = item


def select_scores(path, random_count, challenge_count, seed):
    rng = random.Random(seed)
    by_recommendation = {0: [], 1: []}
    group_counts = {0: 0, 1: 0}
    challenge_rows = []
    challenge_total = 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            label = int(row["recommended"])
            group_counts[label] += 1
            group_limit = random_count // 2 + (1 if label == 1 and random_count % 2 else 0)
            reservoir_add(by_recommendation[label], row, group_counts[label], group_limit, rng)
            # Diagnostic sample only: disagreement with the Steam recommendation.
            mismatch = (float(row["sentiment_score"]) >= 0.5) != bool(int(row["recommended"]))
            if mismatch:
                challenge_total += 1
                reservoir_add(challenge_rows, row, challenge_total, challenge_count, rng)
    random_rows = by_recommendation[0] + by_recommendation[1]
    rng.shuffle(random_rows)
    random_ids = {row["review_id"] for row in random_rows}
    challenge_rows = [row for row in challenge_rows if row["review_id"] not in random_ids]
    return random_rows, challenge_rows


def make_audit(scores, raw, output, random_count, challenge_count, seed):
    if random_count < 4 or challenge_count < 0:
        raise ValueError("random_count must be >= 4 and challenge_count >= 0")
    random_rows, challenge_rows = select_scores(scores, random_count, challenge_count, seed)
    if sum(int(r["recommended"]) == 0 for r in random_rows) < 2 or sum(
            int(r["recommended"]) == 1 for r in random_rows) < 2:
        raise ValueError("Need at least two scored reviews in each Steam recommendation group")
    for row in random_rows:
        row["sample_reason"] = "balanced_random"
    for row in challenge_rows:
        row["sample_reason"] = "recommendation_score_disagreement"
    # Split within each recommendation group so both worksheets retain both groups.
    by_label = {0: [r for r in random_rows if int(r["recommended"]) == 0],
                1: [r for r in random_rows if int(r["recommended"]) == 1]}
    groups = {"development": challenge_rows[:], "holdout": []}
    for rows in by_label.values():
        midpoint = len(rows) // 2
        groups["development"].extend(rows[:midpoint])
        groups["holdout"].extend(rows[midpoint:])
    needed = {row["review_id"] for rows in groups.values() for row in rows}
    converter = OpenCC("t2s")
    texts = {}
    for review in read_reviews(raw):
        key = str(review.get("recommendationid", ""))
        if key in needed and key not in texts:
            texts[key] = clean_text(review.get("review"), converter)
            if len(texts) == len(needed):
                break
    missing = needed - texts.keys()
    if missing:
        raise ValueError(f"Could not locate {len(missing)} sampled reviews in the raw pages")
    output.mkdir(parents=True, exist_ok=True)
    for group, rows in groups.items():
        with (output / f"audit_{group}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            for row in rows:
                text = texts[row["review_id"]]
                writer.writerow({"review_id": row["review_id"], "sample_reason": row["sample_reason"],
                                 "review_text": text,
                                 "recommended": row["recommended"],
                                 "direct_score": round(SnowNLP(text).sentiments, 6),
                                 "segmented_score": row["sentiment_score"],
                                 "manual_label": "", "reason": ""})
        print(f"{group}: {len(rows)} rows")
    print("Keep both worksheets private. Use only development labels to design changes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, default=Path("data/processed/review_scores.csv"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/audit"))
    parser.add_argument("--random-count", type=int, default=120)
    parser.add_argument("--challenge-count", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    make_audit(args.scores, args.raw, args.output, args.random_count,
               args.challenge_count, args.seed)


if __name__ == "__main__":
    main()
