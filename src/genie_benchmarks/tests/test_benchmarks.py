import yaml


def test_benchmarks_file_exists(benchmarks_file):
    assert benchmarks_file.exists()


def test_benchmarks_has_version(benchmarks_file):
    data = yaml.safe_load(benchmarks_file.read_text())
    assert "version" in data
    assert isinstance(data["version"], str)


def test_all_questions_have_required_fields(benchmarks_file):
    data = yaml.safe_load(benchmarks_file.read_text())
    for q in data["benchmark_questions"]:
        assert "id" in q
        assert "question" in q
        assert "expected_sql" in q
        assert "category" in q
        assert "difficulty" in q


def test_question_ids_are_unique(benchmarks_file):
    data = yaml.safe_load(benchmarks_file.read_text())
    ids = [q["id"] for q in data["benchmark_questions"]]
    assert len(ids) == len(set(ids)), "Duplicate benchmark question ids found"


def test_holdout_questions_are_flagged(benchmarks_file):
    data = yaml.safe_load(benchmarks_file.read_text())
    for q in data["benchmark_questions"]:
        if "[holdout_set]" in q["question"]:
            assert q.get("is_holdout") is True, f"{q['id']} mentions holdout_set but is_holdout is not True"


def test_expected_sql_references_valid_table(benchmarks_file):
    data = yaml.safe_load(benchmarks_file.read_text())
    for q in data["benchmark_questions"]:
        assert "test_catalog.dev.sample_orders" in q["expected_sql"], (
            f"{q['id']} does not reference the expected table"
        )