"""Create aggregate charts; source row-level scores remain private."""
import argparse
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def make_plots(source, output):
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("No scored reviews")
    for row in rows:
        row["sentiment_score"] = float(row["sentiment_score"])
        row["recommended"] = int(row["recommended"])
        row["month"] = date.fromisoformat(row["date_utc"]).strftime("%Y-%m")
    output.mkdir(parents=True, exist_ok=True)
    style = {"color": "#7352a4", "edgecolor": "white"}

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist([r["sentiment_score"] for r in rows], bins=20, range=(0, 1), **style)
    ax.set(xlabel="SnowNLP sentiment score", ylabel="Review count", title="Sentiment distribution")
    fig.tight_layout()
    fig.savefig(output / "01_sentiment_distribution.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    groups = [[r["sentiment_score"] for r in rows if r["recommended"] == label] for label in (0, 1)]
    ax.boxplot(groups, patch_artist=True,
               boxprops={"facecolor": "#d5c4e8"}, medianprops={"color": "#5b2e87"})
    ax.set_xticks([1, 2], ["Not recommended", "Recommended"])
    ax.set(ylabel="SnowNLP sentiment score", title="Text score by Steam recommendation", ylim=(0, 1))
    fig.tight_layout()
    fig.savefig(output / "02_score_by_recommendation.png", dpi=160)
    plt.close(fig)

    months = defaultdict(list)
    for row in rows:
        months[row["month"]].append(row["sentiment_score"])
    labels = sorted(months)
    fig, ax = plt.subplots(figsize=(max(8, len(labels) * .6), 5))
    ax.plot(labels, [sum(months[m]) / len(months[m]) for m in labels], marker="o", color="#7352a4")
    ax.set(xlabel="Review creation month (UTC)", ylabel="Mean sentiment score",
           title="Monthly mean sentiment (descriptive only)", ylim=(0, 1))
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    fig.savefig(output / "03_monthly_mean.png", dpi=160)
    plt.close(fig)

    with (output / "monthly_summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["month", "review_count", "mean_score"])
        writer.writerows([m, len(months[m]), round(sum(months[m]) / len(months[m]), 4)] for m in labels)
    print(f"Created 3 charts and monthly summary in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/processed/review_scores.csv"))
    parser.add_argument("--output", type=Path, default=Path("outputs/private"))
    args = parser.parse_args()
    make_plots(args.input, args.output)


if __name__ == "__main__":
    main()
