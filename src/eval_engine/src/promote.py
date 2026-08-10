"""Register the current config version as a UC model version and set an alias.

Usage:
  python src/promote.py --space-config ../insights_copilot/config.yml --alias challenger
"""

import argparse
import tempfile
from pathlib import Path

import mlflow
import yaml
from mlflow import MlflowClient

MODEL_NAME = "test_catalog.dev.genie_eval_registry"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--space-config", required=True)
    parser.add_argument("--alias", required=True, choices=["baseline", "champion", "challenger"])
    args = parser.parse_args()

    mlflow.set_registry_uri("databricks-uc")
    client = MlflowClient()

    cfg = yaml.safe_load(Path(args.space_config).read_text())

    with mlflow.start_run(run_name=f"register-{args.alias}-{cfg.get('config_version', 'unknown')}"):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.yml"
            cfg_path.write_text(yaml.dump(cfg, sort_keys=False))
            mlflow.log_artifact(str(cfg_path))

        try:
            client.create_registered_model(MODEL_NAME)
        except Exception:
            pass  # already exists

        run_id = mlflow.active_run().info.run_id
        model_uri = f"runs:/{run_id}/config.yml"
        mv = client.create_model_version(name=MODEL_NAME, source=model_uri, run_id=run_id)
        client.set_registered_model_alias(MODEL_NAME, args.alias, mv.version)
        client.set_model_version_tag(MODEL_NAME, mv.version, "config_version", cfg.get("config_version", "unknown"))
        client.set_model_version_tag(MODEL_NAME, mv.version, "space_id", cfg.get("space_id", ""))

        print(f"Registered {MODEL_NAME} v{mv.version} → @{args.alias}")


if __name__ == "__main__":
    main()