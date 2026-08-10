TARGET ?= dev
PROFILE ?=

# --- Project directories (relative to repo root) ---
PROJECT_orchestrator := src/orchestrator

# --- Job names per project (must match resources/*.yml job key) ---
JOB_orchestrator := orchestrator_job

# Only add --profile flag if PROFILE is set
PROFILE_FLAG = $(if $(PROFILE),--profile $(PROFILE),)

.PHONY: validate deploy run deploy-run force-reload destroy summary list help

validate:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle validate -t $(TARGET) $(PROFILE_FLAG)

deploy:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle validate -t $(TARGET) $(PROFILE_FLAG) && databricks bundle deploy -t $(TARGET) $(PROFILE_FLAG)

run:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle run $(JOB_$(PROJECT)) -t $(TARGET) $(PROFILE_FLAG)

deploy-run: deploy run

force-reload:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle run $(JOB_$(PROJECT)) -t $(TARGET) $(PROFILE_FLAG) --params '{"setup_catalog": {"force_reload": "true"}}'

destroy:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle destroy -t $(TARGET) $(PROFILE_FLAG)

summary:
	@cd $(PROJECT_$(PROJECT)) && databricks bundle summary -t $(TARGET) $(PROFILE_FLAG)

list:
	@echo "Available projects:"
	@grep '^PROJECT_' Makefile | sed 's/PROJECT_\(.*\) :=.*/  - \1/'

help:
	@echo "Usage: make <target> PROJECT=<name> [TARGET=dev|prod] [PROFILE=name]"
	@echo ""
	@echo "Targets: validate, deploy, run, deploy-run, force-reload, destroy, summary, list"
	@echo "Example: make deploy-run PROJECT=orchestrator PROFILE=test-profile"