from pathlib import Path

import pytest

BENCHMARKS_FILE = Path(__file__).parent.parent / "benchmarks.yml"


@pytest.fixture(scope="session")
def benchmarks_file() -> Path:
    return BENCHMARKS_FILE