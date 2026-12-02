"""Offline checks for the API contract and the basic scoring path."""
import tempfile
import unittest
import csv
import json
from pathlib import Path

from analyze_reviews import analyze, score_text
from collect_reviews import get_page
from make_audit import make_audit
from evaluate_audit import evaluate
from snownlp import SnowNLP


class FakeResponse:
    status_code = 200

    def __init__(self, cursor, reviews):
        self.body = {"response": {"cursor": cursor, "reviews": reviews}}

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


class FakeSession:
    def __init__(self):
        self.request_cursors = []

    def get(self, _url, params, timeout):
        import json
        assert timeout == 30
        cursor = json.loads(params["input_json"])["cursor"]
        self.request_cursors.append(cursor)
        if cursor == "*":
            return FakeResponse("next-page", [{"recommendationid": "1"}])
        if cursor == "next-page":
            return FakeResponse("end", [])
        raise AssertionError(f"Unexpected cursor: {cursor}")


class PipelineTests(unittest.TestCase):
    def test_cursor_is_passed_in_input_json(self):
        session = FakeSession()
        first = get_page(session, "*")
        second = get_page(session, first["response"]["cursor"])
        self.assertEqual(session.request_cursors, ["*", "next-page"])
        self.assertEqual(second["response"]["reviews"], [])

    def test_fixture_can_be_scored_without_network(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "scores.csv"
            analyze(Path("examples/api_fixture"), output)
            self.assertEqual(len(output.read_text(encoding="utf-8-sig").splitlines()), 3)

    def test_short_review_uses_standard_snownlp_call(self):
        text = "农场经营很有趣，音乐也让我放松。"
        self.assertEqual(score_text(text), SnowNLP(text).sentiments)

    def test_private_audit_and_held_out_evaluation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "raw"
            raw.mkdir()
            reviews = []
            with (root / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["review_id", "recommended", "sentiment_score"])
                writer.writeheader()
                for number, recommendation, score in [(1, 1, .8), (2, 1, .7),
                                                       (3, 0, .2), (4, 0, .3)]:
                    writer.writerow({"review_id": number, "recommended": recommendation,
                                     "sentiment_score": score})
                    reviews.append({"recommendationid": number, "review": f"演示评论{number}"})
            (raw / "page_000001.json").write_text(
                json.dumps({"body": {"response": {"reviews": reviews}}}), encoding="utf-8")
            audit = root / "audit"
            make_audit(root / "scores.csv", raw, audit, 4, 0, 42)
            holdout = audit / "audit_holdout.csv"
            with holdout.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            for row in rows:
                row["manual_label"] = "positive" if row["recommended"] == "1" else "negative"
            with holdout.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            output = root / "metrics.json"
            evaluate(holdout, output)
            metrics = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(metrics["binary_labeled"], 2)


if __name__ == "__main__":
    unittest.main()
