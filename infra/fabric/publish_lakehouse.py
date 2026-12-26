# ruff: noqa: E402
# Fabric notebook source. Attach the destination Lakehouse and mark this cell as parameters.
release_id = ""
shortcut_root = "Files/olist_exports"

# Separate notebook cell. Attach the destination Lakehouse before execution.
import json
import re

from notebookutils import mssparkutils
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

TABLES = {
    "dim_date",
    "dim_customers",
    "dim_location",
    "dim_products",
    "dim_sellers",
    "fact_orders",
    "fact_order_items",
    "fact_payments",
    "fact_reviews",
    "kpi_reconciliation",
}
if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{8}T[0-9]{12}Z", release_id):
    raise ValueError("Provide the PostgreSQL export release ID")

spark = SparkSession.builder.getOrCreate()
root = f"{shortcut_root}/{release_id}"
manifest = json.loads(mssparkutils.fs.head(f"{root}/_READY.json", 65536))
if manifest["release"] != release_id or set(manifest["tables"]) != TABLES:
    raise ValueError("Release manifest has the wrong ID or tables")

frames = {}
for table, expected in manifest["tables"].items():
    frame = spark.read.parquet(f"{root}/{table}.parquet")
    if frame.count() != expected:
        raise ValueError(f"{table} has an unexpected row count")
    frames[table] = frame

for table, frame in frames.items():
    frame.write.format("delta").mode("overwrite").option(
        "overwriteSchema", "true"
    ).saveAsTable(table)

spark.createDataFrame(
    [(release_id, manifest["batch"])], ["release_id", "batch_date"]
).withColumn("published_at", F.current_timestamp()).write.format("delta").mode(
    "overwrite"
).saveAsTable("olist_release")
