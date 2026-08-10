# Databricks notebook source
# MAGIC %md
# MAGIC ## Setup: create catalog/schema/table only if missing, never overwrite unless forced

# COMMAND ----------
dbutils.widgets.text("target_schema", "dev")
dbutils.widgets.dropdown("force_reload", "false", ["true", "false"])

target_schema = dbutils.widgets.get("target_schema")
force_reload = dbutils.widgets.get("force_reload") == "true"

CATALOG = "test_catalog"

# COMMAND ----------
# --- Step 1: create catalog only if it doesn't exist ---
catalog_exists = any(row.catalog == CATALOG for row in spark.sql("SHOW CATALOGS").collect())

if not catalog_exists:
    spark.sql(f"CREATE CATALOG {CATALOG}")
    print(f"Created catalog '{CATALOG}'")
else:
    print(f"Catalog '{CATALOG}' already exists — leaving untouched")

# COMMAND ----------
# --- Step 2: create schemas only if missing ---
existing_schemas = [row.databaseName for row in spark.sql(f"SHOW SCHEMAS IN {CATALOG}").collect()]

for schema in ["dev", "prod"]:
    if schema not in existing_schemas:
        spark.sql(f"CREATE SCHEMA {CATALOG}.{schema}")
        print(f"Created schema '{CATALOG}.{schema}'")
    else:
        print(f"Schema '{CATALOG}.{schema}' already exists — leaving untouched")

# COMMAND ----------
# --- Step 3: load CSV only if table doesn't exist, or if forced ---
import os

target_table = f"{CATALOG}.{target_schema}.sample_orders"
table_exists = spark.catalog.tableExists(target_table)

if table_exists and not force_reload:
    print(f"Table '{target_table}' already exists — skipping ingestion (set force_reload=true to override)")
else:
    notebook_dir = os.path.dirname(
        dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    )
    csv_full_path = f"/Workspace{notebook_dir}/../data/sample_orders.csv"

    df = spark.read.option("header", True).option("inferSchema", True).csv(csv_full_path)

    if table_exists and force_reload:
        df.write.mode("overwrite").saveAsTable(target_table)
        print(f"force_reload=true — overwrote '{target_table}' with {df.count()} rows")
    else:
        df.write.saveAsTable(target_table)
        print(f"Created '{target_table}' and loaded {df.count()} rows")

# COMMAND ----------
# --- Step 4: create volume for benchmarks (idempotent) ---
VOLUME_NAME = "shared_files"
volume_full_name = f"{CATALOG}.{target_schema}.{VOLUME_NAME}"

existing_volumes = [row.volume_name for row in spark.sql(f"SHOW VOLUMES IN {CATALOG}.{target_schema}").collect()]

if VOLUME_NAME not in existing_volumes:
    spark.sql(f"CREATE VOLUME {volume_full_name}")
    print(f"Created volume '{volume_full_name}'")
else:
    print(f"Volume '{volume_full_name}' already exists — leaving untouched")