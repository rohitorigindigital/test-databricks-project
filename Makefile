TARGET ?= dev

# --- Project directories (relative to repo root) ---
# Add a new PROJECT_<name> line here whenever you add a new project under src/
PROJECT_orchestrator := src/orchestrator

# --- Job names per project (must match resources/*.yml job key) ---
JOB_orchestrator := orchestrator_job

.PHONY: validate deploy run deploy-run destroy summary list help

# Usage: make validate PROJECT=orchestrator   (run from repo root)
validate:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle validate -t $(TARGET)

deploy:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle validate -t $(TARGET) && databricks bundle deploy -t $(TARGET)

run:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle run $(JOB_$(PROJECT)) -t $(TARGET)

deploy-run: deploy run

destroy:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle destroy -t $(TARGET)

summary:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle summary -t $(TARGET)

list:
	@echo "Available projects:"
	@grep '^PROJECT_' Makefile | sed 's/PROJECT_\(.*\) :=.*/  - \1/'

help:
	@echo "Usage: make <target> PROJECT=<name> [TARGET=dev|prod]"
	@echo ""
	@echo "Targets: validate, deploy, run, deploy-run, destroy, summary, list"
	@echo "Example: make deploy-run PROJECT=orchestrator"