TARGET ?= dev
PROFILE ?=

# Only add --profile flag if PROFILE is set
PROFILE_FLAG = $(if $(PROFILE),--profile $(PROFILE),)


# Only add --benchmark-version flag if BENCHMARK_VERSION is set
BENCHMARK_VERSION_FLAG = $(if $(BENCHMARK_VERSION),--benchmark-version $(BENCHMARK_VERSION),)

.PHONY: help \
        validate-orchestrator deploy-orchestrator run-orchestrator deploy-run-orchestrator force-reload-orchestrator destroy-orchestrator summary-orchestrator \
        genie-publish-baseline genie-publish-challenger

# ============================================================
# Orchestrator project (src/orchestrator)
# ============================================================

validate-orchestrator:
	@cd src/orchestrator && databricks bundle validate -t $(TARGET) $(PROFILE_FLAG)

deploy-orchestrator:
	@cd src/orchestrator && databricks bundle validate -t $(TARGET) $(PROFILE_FLAG) && databricks bundle deploy -t $(TARGET) $(PROFILE_FLAG)

run-orchestrator:
	@cd src/orchestrator && databricks bundle run orchestrator_job -t $(TARGET) $(PROFILE_FLAG)

deploy-run-orchestrator: deploy-orchestrator run-orchestrator

force-reload-orchestrator:
	@cd src/orchestrator && databricks bundle run orchestrator_job -t $(TARGET) $(PROFILE_FLAG) --params '{"setup_catalog": {"force_reload": "true"}}'

destroy-orchestrator:
	@cd src/orchestrator && databricks bundle destroy -t $(TARGET) $(PROFILE_FLAG)

summary-orchestrator:
	@cd src/orchestrator && databricks bundle summary -t $(TARGET) $(PROFILE_FLAG)

# ============================================================
# Insights Copilot / Genie project (src/insights_copilot)
# Not a bundle — uses the Databricks SDK directly via publish.py
# ============================================================

.PHONY: genie-publish-baseline genie-publish-challenger

genie-publish-baseline: ## Publish baseline Genie space from baseline_seed.yml
	cd src/insights_copilot && uv run python src/publish.py --config baseline_seed.yml $(PROFILE_FLAG)

genie-publish-challenger: ## Publish challenger Genie space, optionally embedding benchmarks (set BENCHMARK_VERSION=x.y.z)
	cd src/insights_copilot && uv run python src/publish.py --config config.yml $(PROFILE_FLAG) $(BENCHMARK_VERSION_FLAG)


# ============================================================
# Genie Benchmarks project (src/genie_benchmarks)
# ============================================================

.PHONY: upload-benchmarks

upload-benchmarks: ## Upload benchmarks.yml (train + test split) to the UC volume
	cd src/genie_benchmarks && uv run python src/upload_benchmarks.py $(PROFILE_FLAG)

# ============================================================
# tests validating benchmarks.yml structure
# ============================================================

.PHONY: test-benchmarks

test-benchmarks: ## Run tests validating benchmarks.yml structure
	cd src/genie_benchmarks && uv run pytest tests/ -v

# ============================================================
# Eval Engine (src/eval_engine)
# ============================================================

.PHONY: eval-run-train eval-run-test eval-promote

eval-run-train:
	cd src/eval_engine && uv run python src/run.py --space-config ../insights_copilot/config.yml --benchmark-set train --benchmark-version $(BENCHMARK_VERSION) --space-type challenger $(PROFILE_FLAG)

eval-run-test:
	cd src/eval_engine && uv run python src/run.py --space-config ../insights_copilot/config.yml --benchmark-set test --benchmark-version $(BENCHMARK_VERSION) --space-type challenger $(PROFILE_FLAG)

eval-promote:
	cd src/eval_engine && uv run python src/promote.py --space-config ../insights_copilot/config.yml --alias challenger

# ============================================================
# Help
# ============================================================

help:
	@echo "Orchestrator commands:"
	@echo "  make validate-orchestrator PROFILE=test-profile"
	@echo "  make deploy-orchestrator PROFILE=test-profile"
	@echo "  make run-orchestrator PROFILE=test-profile"
	@echo "  make deploy-run-orchestrator PROFILE=test-profile"
	@echo "  make force-reload-orchestrator PROFILE=test-profile"
	@echo "  make destroy-orchestrator PROFILE=test-profile"
	@echo "  make summary-orchestrator PROFILE=test-profile"
	@echo ""
	@echo "Genie / Insights Copilot commands:"
	@echo "  make genie-publish-baseline PROFILE=test-profile"
	@echo "  make genie-publish-challenger PROFILE=test-profile"
	@echo ""
	@echo "Optional: TARGET=dev|prod (default: dev, orchestrator only)"