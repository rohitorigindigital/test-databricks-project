# Databricks notebook source
# MAGIC %md
# MAGIC ## Sample Lakeflow Declarative Pipeline
# MAGIC Reads the sample_orders table and builds a materialized view on top of it.

# COMMAND ----------
import dlt
from pyspark.sql.functions import col

@dlt.table(
    comment="Raw orders ingested as a streaming table"
)
def orders_raw():
    return spark.readStream.table("workspace.default.sample_orders")

# COMMAND ----------
@dlt.table(
    comment="Aggregated revenue by region and product"
)
def orders_summary():
    df = dlt.read("orders_raw")
    return (
        df.groupBy("region", "product")
          .agg({"total_amount": "sum", "order_id": "count"})
          .withColumnRenamed("sum(total_amount)", "total_revenue")
          .withColumnRenamed("count(order_id)", "order_count")
    )