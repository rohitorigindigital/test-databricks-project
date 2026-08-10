"""Run a Genie space evaluation against a benchmark set and log results to MLflow.

For each benchmark question: asks the Genie space the question, executes both
Genie's generated SQL and the expected_sql against the warehouse, and compares
result sets for an exact-match pass/fail. Logs pass_rate and other metrics to
an MLflow run, plus a genie_eval_result.json artifact with per-question detail.

Usage:
  python src/run.py --space-config ../insights_copilot/config.yml --benchmark-set train --benchmark-version 1.0.0 --space-type challenger
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import sys
import tempfile
import time
from pathlib import Path

import mlflow
import yaml
from databricks.sdk import WorkspaceClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_VOLUME_ROOT = "/Volumes/test_catalog/dev/shared_files"
EXPERIMENT_NAME_TEMPLATE = "/Users/{user}/insights-copilot-eval"


def load_benchmark_set(w: WorkspaceClient, version: str, benchmark_set: str, volume_root: str) -> list[dict]:
    path = f"{volume_root}/benchmarks/{version}/{benchmark_set}.yaml"
    resp = w.files.download(path)
    raw = resp.contents.read()
    data = yaml.safe_load(io.BytesIO(raw))
    return data["benchmark_questions"]


def run_sql(w: WorkspaceClient, warehouse_id: str, sql: str) -> list[tuple]:
    """Execute SQL via the warehouse and return the result rows as a list of tuples."""
    resp = w.statement_execution.execute_statement(warehouse_id=warehouse_id, statement=sql, wait_timeout="30s")
    if resp.status.state.value != "SUCCEEDED":
        raise RuntimeError(f"Query failed: {resp.status}")
    rows = resp.result.data_array or []
    return [tuple(row) for row in rows]


def ask_genie(w: WorkspaceClient, space_id: str, question: str) -> tuple[str | None, list[tuple] | None]:
    """Ask Genie a question, return (generated_sql, result_rows) or (None, None) on failure."""
    conv = w.genie.start_conversation_and_wait(space_id=space_id, content=question)
    for attachment in conv.attachments or []:
        if attachment.query is not None:
            sql = attachment.query.query
            # Genie's own execution result, if available
            try:
                result = w.genie.get_message_query_result(
                    space_id=space_id,
                    conversation_id=conv.conversation_id,
                    message_id=conv.id,
                )
                rows = [tuple(r) for r in (result.statement_response.result.data_array or [])]
            except Exception:
                rows = None
            return sql, rows
    return None, None


def assess_question(genie_rows: list[tuple] | None, expected_rows: list[tuple]) -> str:
    if genie_rows is None:
        return "NEEDS_REVIEW"
    if set(genie_rows) == set(expected_rows):
        return "GOOD"
    return "BAD"


def run_eval(
    w: WorkspaceClient,
    space_id: str,
    warehouse_id: str,
    questions: list[dict],
) -> dict:
    results = []
    start = time.time()

    for q in questions:
        q_start = time.time()
        try:
            expected_rows = run_sql(w, warehouse_id, q["expected_sql"])
        except Exception as e:
            logger.warning("Failed to run expected_sql for %s: %s", q["id"], e)
            results.append({"benchmark_question_id": q["id"], "assessment": "NEEDS_REVIEW", "error": str(e)})
            continue

        genie_sql, genie_rows = ask_genie(w, space_id, q["question"])
        assessment = assess_question(genie_rows, expected_rows)
        results.append({
            "benchmark_question_id": q["id"],
            "assessment": assessment,
            "genie_sql": genie_sql,
            "elapsed_s": round(time.time() - q_start, 2),
        })
        logger.info("[%s] %s", assessment, q["id"])

    duration = time.time() - start
    num_correct = sum(1 for r in results if r["assessment"] == "GOOD")
    num_needs_review = sum(1 for r in results if r["assessment"] == "NEEDS_REVIEW")
    num_wrong = sum(1 for r in results if r["assessment"] == "BAD")
    total = len(results)

    return {
        "questions": results,
        "metrics": {
            "num_questions": total,
            "num_correct": num_correct,
            "num_needs_review": num_needs_review,
            "num_wrong": num_wrong,
            "pass_rate": num_correct / total if total else 0.0,
            "duration_s": round(duration, 2),
            "avg_time_per_question_s": round(duration / total, 2) if total else 0.0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--space-config", required=True, help="Path to the space's config YAML (e.g. ../insights_copilot/config.yml)")
    parser.add_argument("--benchmark-set", required=True, choices=["train", "test"])
    parser.add_argument("--benchmark-version", required=True)
    parser.add_argument("--space-type", required=True, help="baseline | champion | challenger")
    parser.add_argument("--volume-root", default=DEFAULT_VOLUME_ROOT)
    parser.add_argument("--profile", default=None)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile) if args.profile else WorkspaceClient()

    space_cfg_path = Path(args.space_config)
    space_cfg = yaml.safe_load(space_cfg_path.read_text())
    space_id = space_cfg["space_id"]
    warehouse_id = space_cfg["warehouse_id"]
    config_version = space_cfg.get("config_version", "unknown")

    questions = load_benchmark_set(w, args.benchmark_version, args.benchmark_set, args.volume_root)
    logger.info("Running %d %s questions against space_id=%s", len(questions), args.benchmark_set, space_id)

    result = run_eval(w, space_id, warehouse_id, questions)

    user = w.current_user.me().user_name
    experiment_name = EXPERIMENT_NAME_TEMPLATE.format(user=user)
    mlflow.set_experiment(experiment_name)

    with mlflow.start_run(run_name=f"{args.space_type}-{args.benchmark_set}-{config_version}") as run:
        mlflow.set_tags({
            "space_type": args.space_type,
            "benchmark_set": args.benchmark_set,
            "benchmark_version": args.benchmark_version,
            "config_version": config_version,
            "space_id": space_id,
        })
        mlflow.log_metrics(result["metrics"])

        with tempfile.TemporaryDirectory() as tmp:
            artifact_path = Path(tmp) / "genie_eval_result.json"
            artifact_path.write_text(json.dumps(result, indent=2))
            mlflow.log_artifact(str(artifact_path))

        logger.info("Logged eval run: %s (pass_rate=%.1f%%)", run.info.run_id, result["metrics"]["pass_rate"] * 100)


if __name__ == "__main__":
    main()