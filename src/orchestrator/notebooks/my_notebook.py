# Databricks notebook source
# COMMAND ----------
# MAGIC %md
# MAGIC ## Orchestrator sample job
# MAGIC Generates sample sales data, writes it as a Delta table, then runs a simple aggregation.

# COMMAND ----------
import pandas as pd
from datetime import datetime, timedelta
import random

# --- Generate sample data (no external file needed) ---
random.seed(42)
regions = ["North", "South", "East", "West"]
products = ["Widget", "Gadget", "Gizmo", "Doohickey"]

rows = []
start_date = datetime(2026, 1, 1)
for i in range(200):
    rows.append({
        "order_id": i + 1,
        "order_date": (start_date + timedelta(days=random.randint(0, 200))).strftime("%Y-%m-%d"),
        "region": random.choice(regions),
        "product": random.choice(products),
        "quantity": random.randint(1, 20),
        "unit_price": round(random.uniform(5.0, 150.0), 2),
    })

pdf = pd.DataFrame(rows)
pdf["total_amount"] = pdf["quantity"] * pdf["unit_price"]

# COMMAND ----------
# --- Convert to Spark DataFrame ---
df = spark.createDataFrame(pdf)
display(df)

# COMMAND ----------
# --- Write as a managed Delta table in Unity Catalog ---
# Replace 'workspace' with your actual catalog name if different
# (check the Catalog tab in the sidebar to confirm what's available)
CATALOG = "workspace"
SCHEMA = "default"
TABLE = "sample_orders"

df.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.{TABLE}")
print(f"Wrote {df.count()} rows to {CATALOG}.{SCHEMA}.{TABLE}")

# COMMAND ----------
# --- Simple aggregation to prove the pipeline works end-to-end ---
summary = spark.sql(f"""
    SELECT region, product, SUM(total_amount) AS total_revenue, COUNT(*) AS order_count
    FROM {CATALOG}.{SCHEMA}.{TABLE}
    GROUP BY region, product
    ORDER BY total_revenue DESC
""")
display(summary)