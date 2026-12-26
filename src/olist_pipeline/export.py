"""Export a consistent PostgreSQL Gold release to Parquet for Fabric."""

import argparse
import json
import shutil
import uuid
from datetime import UTC
from pathlib import Path

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
from psycopg import sql

from .cli import LOCK

TABLES = (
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
)
ARROW_TYPES = {
    16: pa.bool_(),
    20: pa.int64(),
    23: pa.int32(),
    25: pa.string(),
    1082: pa.date32(),
    1114: pa.timestamp("us"),
    1700: pa.decimal128(38, 6),
}


def export_table(connection: psycopg.Connection, table: str, folder: Path) -> int:
    with connection.cursor(name=f"export_{table}") as stream:
        stream.execute(sql.SQL("select * from gold.{}").format(sql.Identifier(table)))
        schema = pa.schema(
            [
                (column.name, ARROW_TYPES[column.type_code])
                for column in stream.description
            ]
        )
        count = 0
        with pq.ParquetWriter(
            folder / f"{table}.parquet", schema, compression="snappy"
        ) as writer:
            while records := stream.fetchmany(8192):
                arrays = [
                    pa.array(values, type=field.type)
                    for field, values in zip(
                        schema, zip(*records, strict=True), strict=True
                    )
                ]
                writer.write_table(pa.Table.from_arrays(arrays, schema=schema))
                count += len(records)
        return count


def export_release(output: Path) -> Path:
    with psycopg.connect() as connection:
        connection.execute("set transaction isolation level repeatable read read only")
        # Take a shared lock before obtaining the release snapshot. The publisher uses the exclusive lock.
        if not connection.execute(
            "select pg_try_advisory_xact_lock_shared(%s)", (LOCK,)
        ).fetchone()[0]:
            raise RuntimeError(
                "Wait for the current batch before exporting a Gold release"
            )
        release = connection.execute(
            "select batch_date, published_at from pipeline_ops.batch where stage='published' order by published_at desc limit 1"
        ).fetchone()
        if release is None:
            raise RuntimeError("Publish a Gold batch before exporting")
        batch, published_at = release
        published_at = published_at.astimezone(UTC)
        destination = output / f"{batch.isoformat()}-{published_at:%Y%m%dT%H%M%S%fZ}"
        if (destination / "_READY.json").is_file():
            return destination
        scratch = output / f".export-{uuid.uuid4().hex}"
        scratch.mkdir(parents=True)
        try:
            counts = {
                table: export_table(connection, table, scratch) for table in TABLES
            }
            manifest = {
                "release": destination.name,
                "batch": batch.isoformat(),
                "tables": counts,
            }
            (scratch / "_READY.json").write_text(json.dumps(manifest, indent=2) + "\n")
            scratch.rename(destination)
        finally:
            if scratch.exists():
                shutil.rmtree(scratch)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/lake/exports"))
    print(export_release(parser.parse_args().out))


if __name__ == "__main__":
    main()
