"""Portable PySpark cleansing, used by the local runner and Fabric notebook."""

import json
import os
import shutil
import uuid
from collections.abc import Iterable
from pathlib import Path

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from .contracts import TABLES, Table

STATES = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
STATUSES = "approved canceled created delivered invoiced processing shipped unavailable".split()
ACCENTS = "áàâãäéèêëíìîïóòôõöúùûüçñ"
NORMALIZED = "aaaaaeeeeiiiiooooouuuucn"


def spark_session() -> SparkSession:
    spark = (
        SparkSession.builder.appName("olist-silver")
        .master(os.getenv("SPARK_MASTER", "local[2]"))
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", os.getenv("SPARK_PARTITIONS", "4"))
        .config("spark.driver.memory", os.getenv("SPARK_DRIVER_MEMORY", "2g"))
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    return spark


def normalize(value: Column, kind: str) -> Column:
    if kind == "city":
        return F.translate(F.lower(value), ACCENTS, NORMALIZED)
    if kind == "label":
        return F.lower(value)
    if kind == "state":
        upper = F.upper(value)
        return F.when(upper.isin(STATES), upper)
    if kind == "status":
        lower = F.lower(value)
        return F.when(lower.isin(STATUSES), lower)
    if kind == "zip":
        return F.when(value.rlike(r"^[0-9]{1,5}$"), F.lpad(value, 5, "0"))
    if kind == "timestamp":
        return F.when(
            value.rlike(r"^\d{4}-\d{2}-\d{2}( \d{2}:\d{2}:\d{2})?$"),
            value.try_cast("timestamp"),
        )
    if kind in {"integer", "nonnegative", "score"}:
        number = F.when(value.rlike(r"^-?\d+$"), value.try_cast("int"))
        if kind == "score":
            return F.when(number.between(1, 5), number)
        return F.when(number >= int(kind == "integer"), number)
    if kind == "money":
        money = F.when(
            value.rlike(r"^\d+(\.\d{1,2})?$"), value.try_cast("decimal(16,2)")
        )
        return F.when(money >= 0, money)
    if kind in {"latitude", "longitude"}:
        coord = value.try_cast("decimal(12,8)")
        bounds = (-34, 6) if kind == "latitude" else (-74, -28)
        return F.when(coord.between(*bounds), coord)
    return value


def codes(checks: Iterable[Column]) -> Column:
    return F.concat_ws("|", *checks)


def clean(frame: DataFrame, table: Table) -> DataFrame:
    fields, errors, warnings = [], [], []
    for column in table.columns:
        trimmed = F.trim(F.regexp_replace(F.col(column.name), r"\s+", " "))
        raw = F.when(trimmed != "", trimmed)
        normalized = normalize(raw, column.kind)
        fields.append(normalized.alias(column.name))
        invalid = F.when(
            raw.isNotNull() & normalized.isNull(), F.lit(f"invalid:{column.name}")
        )
        if column.required:
            errors.extend(
                [F.when(raw.isNull(), F.lit(f"missing:{column.name}")), invalid]
            )
        else:
            warnings.append(invalid)
    result = frame.select(
        "_source_row",
        *fields,
        codes(errors).alias("_reasons"),
        codes(warnings).alias("_warnings"),
    )
    if table.keys == ("observation_id",):
        result = result.withColumn(
            "observation_id",
            F.sha2(F.to_json(F.struct(*[field.name for field in table.columns])), 256),
        )

    # Invalid rows must never take precedence over a valid row with the same key.
    by_key = Window.partitionBy(*table.keys).orderBy(
        (F.col("_reasons") != "").asc(), F.col("_source_row").desc()
    )
    rank = F.row_number().over(by_key)
    return result.withColumn(
        "_reasons",
        F.when(
            (F.col("_reasons") == "") & (rank > 1), F.lit("duplicate_key")
        ).otherwise(F.col("_reasons")),
    )


def transform(spark: SparkSession, lake: Path, manifest: dict) -> Path:
    batch = manifest["batch"]
    destination = lake / "silver" / batch
    marker = destination / "manifest.json"
    if marker.is_file():
        if json.loads(marker.read_text())["sha256"] != manifest["sha256"]:
            raise ValueError(f"Silver fingerprint mismatch for {batch}")
        return destination
    scratch = destination.with_name(f".{batch}-{uuid.uuid4().hex}")
    scratch.mkdir(parents=True)
    try:
        for name in manifest["rows"]:
            frame = spark.read.parquet(str(lake / "bronze" / batch / f"{name}.parquet"))
            clean(frame, TABLES[name]).write.mode("error").parquet(str(scratch / name))
        (scratch / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        scratch.rename(destination)
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)
    return destination
