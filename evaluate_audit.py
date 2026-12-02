"""Compare direct and segmented SnowNLP scores against private human labels."""
import argparse
import csv
import json
from pathlib import Path


def evaluate(path, output):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    valid = [row for row in rows if row.get("sample_reason") == "balanced_random"
             and row["manual_label"].strip().lower() in {"positive", "negative"}]
    excluded = len(rows) - len(valid)
    if not valid:
        raise ValueError("No positive/negative human labels. Fill manual_label first")
    result = {"source": str(path), "total_rows": len(rows), "binary_labeled": len(valid),
              "excluded_challenge_mixed_unclear_or_blank": excluded, "threshold_for_comparison": 0.5,
              "sampling_note": "Holdout is balanced by Steam recommendation, not a population prevalence estimate.",
              "human_positive": sum(r["manual_label"].strip().lower() == "positive" for r in valid),
              "human_negative": sum(r["manual_label"].strip().lower() == "negative" for r in valid),
              "models": {}}
    for name, field in (("direct", "direct_score"), ("segmented", "segmented_score")):
        confusion = {"TP": 0, "TN": 0, "FP": 0, "FN": 0}
        for row in valid:
            truth = row["manual_label"].strip().lower() == "positive"
            prediction = float(row[field]) >= 0.5
            key = ("T" if prediction == truth else "F") + ("P" if prediction else "N")
            confusion[key] += 1
        result["models"][name] = {"accuracy": round((confusion["TP"] + confusion["TN"]) / len(valid), 4),
                                  "positive_recall": round(confusion["TP"] / (confusion["TP"] + confusion["FN"]), 4)
                                  if confusion["TP"] + confusion["FN"] else None,
                                  "negative_recall": round(confusion["TN"] / (confusion["TN"] + confusion["FP"]), 4)
                                  if confusion["TN"] + confusion["FP"] else None,
                                  "confusion": confusion}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/processed/audit/audit_holdout.csv"))
    parser.add_argument("--output", type=Path, default=Path("outputs/private/audit_metrics.json"))
    args = parser.parse_args()
    evaluate(args.input, args.output)


if __name__ == "__main__":
    main()
