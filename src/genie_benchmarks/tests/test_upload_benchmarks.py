import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from upload_benchmarks import load_benchmarks  # noqa: E402


def test_train_test_split(benchmarks_file):
    bf = load_benchmarks(benchmarks_file)
    questions = bf["benchmark_questions"]

    train = [q for q in questions if not q.get("is_holdout")]
    test = [q for q in questions if q.get("is_holdout")]

    assert len(train) > 0, "No training questions found"
    assert len(test) > 0, "No holdout questions found"
    assert len(train) + len(test) == len(questions)