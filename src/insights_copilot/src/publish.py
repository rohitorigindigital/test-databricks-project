"""Publish a Genie space config to Databricks.

Reads the specified YAML config and calls create_space (first run) or
update_space (subsequent runs, once space_id is known) — writing the
resulting space_id back into the YAML file automatically.

Optionally embeds benchmark questions (train + test) from a Unity Catalog
volume into the space's serialized_space.benchmarks, for use with Genie's
native Evaluation feature.

Usage:
  python src/publish.py --config baseline_seed.yml
  python src/publish.py --config config.yml --profile test-profile
  python src/publish.py --config config.yml --benchmark-version 1.0.0
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import sys
from pathlib import Path

import yaml
from databricks.sdk import WorkspaceClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

CONFIGS_DIR = Path(__file__).parent.parent
DEFAULT_VOLUME_ROOT = "/Volumes/test_catalog/dev/shared_files"


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def save_config(path: Path, config: dict) -> None:
    path.write_text(yaml.dump(config, sort_keys=False))


def load_benchmark_set(w: WorkspaceClient, version: str, benchmark_set: str, volume_root: str) -> dict:
    path = f"{volume_root}/benchmarks/{version}/{benchmark_set}.yaml"
    logger.info("loading benchmarks from %s", path)
    resp = w.files.download(path)
    raw = resp.contents.read()
    return yaml.safe_load(io.BytesIO(raw))


def load_all_benchmarks(w: WorkspaceClient, version: str, volume_root: str) -> list[dict]:
    train = load_benchmark_set(w, version, "train", volume_root)
    test = load_benchmark_set(w, version, "test", volume_root)
    return train["benchmark_questions"] + test["benchmark_questions"]


def to_hex_id(readable_id: str) -> str:
    """Deterministically convert a human-readable id into a 32-char lowercase hex id,
    since the API requires benchmark_question.id to be a 32-hex UUID without hyphens."""
    return hashlib.md5(readable_id.encode()).hexdigest()


def embed_benchmarks(space_config: dict, benchmarks: list[dict]) -> None:
    """Write all benchmarks into serialized_space.benchmarks.questions (sorted by id)."""
    questions = sorted(
        [
            {
                "id": to_hex_id(q["id"]),
                "question": [q["question"]],
                "answer": [{"content": [q["expected_sql"]], "format": "SQL"}],
            }
            for q in benchmarks
        ],
        key=lambda bq: bq["id"],
    )
    space_config["benchmarks"] = {"questions": questions}
    logger.info("embedded %d benchmark questions into space config", len(questions))


def build_serialized_space(cfg: dict, benchmarks: list[dict] | None = None) -> str:
    space_config = dict(cfg["serialized_space"])
    # Confirmed required by the API: ExportConverter only accepts version 1 or 2.
    # Without this, the field defaults to 0 and create_space/update_space is rejected.
    space_config.setdefault("version", 2)
    if benchmarks is not None:
        embed_benchmarks(space_config, benchmarks)
    return json.dumps(space_config)


def publish_space(w: WorkspaceClient, config_path: Path, benchmarks: list[dict] | None = None) -> str:
    cfg = load_config(config_path)

    serialized = build_serialized_space(cfg, benchmarks)
    title = cfg["title"]
    description = cfg.get("description", "")
    warehouse_id = cfg["warehouse_id"]

    space_id = cfg.get("space_id")

    if space_id:
        w.genie.update_space(
            space_id=space_id,
            title=title,
            description=description,
            warehouse_id=warehouse_id,
            serialized_space=serialized,
        )
        logger.info("Updated existing space_id=%s title=%s", space_id, title)
    else:
        space = w.genie.create_space(
            warehouse_id=warehouse_id,
            serialized_space=serialized,
            title=title,
            description=description,
        )
        space_id = space.space_id
        cfg["space_id"] = space_id
        save_config(config_path, cfg)
        logger.info("Created new space_id=%s title=%s (saved back to %s)", space_id, title, config_path.name)

    return space_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="Config filename relative to insights_copilot root (e.g. baseline_seed.yml)")
    parser.add_argument("--profile", default=None, help="Databricks CLI profile (~/.databrickscfg)")
    parser.add_argument("--benchmark-version", default=None, help="Benchmark version to embed (e.g. 1.0.0); skips benchmark embedding if omitted")
    parser.add_argument("--volume-root", default=DEFAULT_VOLUME_ROOT, help=f"UC volume root (default: {DEFAULT_VOLUME_ROOT})")
    args = parser.parse_args()

    config_path = CONFIGS_DIR / args.config
    if not config_path.exists():
        logger.error("Config not found: %s", config_path)
        sys.exit(1)

    w = WorkspaceClient(profile=args.profile) if args.profile else WorkspaceClient()

    benchmarks: list[dict] | None = None
    if args.benchmark_version:
        benchmarks = load_all_benchmarks(w, args.benchmark_version, args.volume_root)
        logger.info("loaded %d total benchmarks (train + test)", len(benchmarks))

    space_id = publish_space(w, config_path, benchmarks)
    logger.info("Done. space_id=%s", space_id)


if __name__ == "__main__":
    main()