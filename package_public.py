"""Build a GitHub-ready ZIP from an explicit allowlist; exclude local data."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
PUBLIC_FILES = [
    ".gitignore", "README.md", "requirements.txt", "collect_reviews.py",
    "analyze_reviews.py", "plot_results.py", "make_audit.py",
    "evaluate_audit.py", "package_public.py",
    "docs/how-snownlp-works.md", "docs/improvement-plan.md",
    "docs/method.md", "docs/parameters.md", "docs/project-rules.md",
    "examples/api_fixture/page_000001.json", "examples/demo_scores.csv",
    "examples/figures/README.md", "examples/figures/monthly_summary.csv",
    "examples/figures/01_sentiment_distribution.png",
    "examples/figures/02_score_by_recommendation.png",
    "examples/figures/03_monthly_mean.png", "tests/test_pipeline.py",
]


def public_files():
    files = [ROOT / name for name in PUBLIC_FILES]
    missing = [path for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError(missing)
    return sorted(files)


def package(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    files = public_files()
    with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, arcname=str(Path(ROOT.name) / path.relative_to(ROOT)))
    print(f"Packaged {len(files)} public files: {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT.parent.parent / "deliverables" / "stardew-review-sentiment-github.zip")
    args = parser.parse_args()
    package(args.output)


if __name__ == "__main__":
    main()
