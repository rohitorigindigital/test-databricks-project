"""Publish versioned benchmark sets to a Unity Catalog volume.

Reads benchmarks.yml, splits questions by is_holdout flag, and uploads to:
  /Volumes/test_catalog/dev/shared_files/benchmarks/{version}/train.yaml
  /Volumes/test_catalog/dev/shared_files/benchmarks/{version}/test.yaml

Ensures the target volume exists (idempotent) before uploading.
"""

import argparse
import io
import logging
import sys
from pathlib import Path

import yaml
from databricks.sdk import WorkspaceClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_VOLUME_ROOT = "/Volumes/test_catalog/dev/shared_files"
DEFAULT_CATALOG = "test_catalog"
DEFAULT_SCHEMA = "dev"
DEFAULT_VOLUME_NAME = "shared_files"


def ensure_volume_exists(w: WorkspaceClient, catalog: str, schema: str, volume: str) -> None:
    """Create the UC volume if it doesn't already exist (idempotent)."""
    from databricks.sdk.service.catalog import VolumeType

    full_name = f"{catalog}.{schema}.{volume}"
    try:
        w.volumes.read(full_name)
        logger.info("Volume %s already exists — leaving untouched", full_name)
    except Exception:
        w.volumes.create(
            catalog_name=catalog,
            schema_name=schema,
            name=volume,
            volume_type=VolumeType.MANAGED,
        )
        logger.info("Created volume %s", full_name)


def load_benchmarks(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def publish_benchmarks(w: WorkspaceClient, path: Path, volume_root: str) -> tuple[str, str]:
    bf = load_benchmarks(path)
    version = bf["version"]
    questions = bf["benchmark_questions"]

    train = [q for q in questions if not q.get("is_holdout")]
    test = [q for q in questions if q.get("is_holdout")]

    base = f"{volume_root}/benchmarks/{version}"
    train_dest = f"{base}/train.yaml"
    test_dest = f"{base}/test.yaml"

    train_payload = yaml.dump(
        {"version": version, "set": "train", "benchmark_questions": train},
        default_flow_style=False, allow_unicode=True, sort_keys=False,
    )
    test_payload = yaml.dump(
        {"version": version, "set": "test", "benchmark_questions": test},
        default_flow_style=False, allow_unicode=True, sort_keys=False,
    )

    w.files.upload(train_dest, io.BytesIO(train_payload.encode()), overwrite=True)
    w.files.upload(test_dest, io.BytesIO(test_payload.encode()), overwrite=True)

    return train_dest, test_dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume-root", default=DEFAULT_VOLUME_ROOT, help="UC volume root path (default: %(default)s)")
    parser.add_argument("--profile", default=None, help="Databricks config profile (~/.databrickscfg)")
    args = parser.parse_args()

    benchmarks_file = Path(__file__).parent.parent / "benchmarks.yml"
    if not benchmarks_file.exists():
        logger.error("Benchmarks file not found: %s", benchmarks_file)
        sys.exit(1)

    w = WorkspaceClient(profile=args.profile) if args.profile else WorkspaceClient()

    ensure_volume_exists(w, DEFAULT_CATALOG, DEFAULT_SCHEMA, DEFAULT_VOLUME_NAME)

    train_dest, test_dest = publish_benchmarks(w, benchmarks_file, args.volume_root)
    logger.info("train → %s", train_dest)
    logger.info("test  → %s", test_dest)


if __name__ == "__main__":
    main()