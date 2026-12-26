"""Land immutable, string-preserving CSV records as Parquet."""

import csv
import hashlib
import json
import shutil
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .contracts import TABLES

METADATA = {
    "_source_row": pa.int64(),
    "_source_file": pa.string(),
    "_batch": pa.string(),
    "_ingested_at": pa.timestamp("us", tz="UTC"),
}


def read_header(reader: Iterator[list[str]], name: str) -> list[str]:
    fields = next(reader, [])
    required = {column.name for column in TABLES[name].columns}
    if not required.issubset(fields):
        raise ValueError(f"{name}: missing columns {sorted(required - set(fields))}")
    if len(set(fields)) != len(fields) or any(
        not field or field.startswith("_") for field in fields
    ):
        raise ValueError(f"{name}: duplicate, blank or reserved CSV header")
    return fields


def land_file(
    source: Path, destination: Path, name: str, batch: str, stamp: datetime
) -> int:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        fields = read_header(reader, name)
        schema = pa.schema(
            [(field, pa.string()) for field in fields] + list(METADATA.items())
        )
        count = 0
        with pq.ParquetWriter(destination, schema, compression="snappy") as writer:
            rows = []
            for count, values in enumerate(reader, 1):
                if len(values) != len(fields):
                    raise ValueError(
                        f"{source.name}: wrong field count at record {count}"
                    )
                row = dict(zip(fields, values, strict=True))
                row.update(
                    _source_row=count,
                    _source_file=source.name,
                    _batch=batch,
                    _ingested_at=stamp,
                )
                rows.append(row)
                if len(rows) == 20_000:
                    writer.write_table(pa.Table.from_pylist(rows, schema=schema))
                    rows.clear()
            if rows:
                writer.write_table(pa.Table.from_pylist(rows, schema=schema))
    return count


def inventory(source: Path) -> dict[str, str]:
    result = {}
    for name, table in TABLES.items():
        path = source / table.filename(name)
        if path.is_file():
            with path.open("rb") as stream:
                result[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    if not result:
        raise ValueError(f"No recognized Olist CSVs at {source}")
    return result


def land(source: Path, lake: Path, batch: date, *, require_full: bool = False) -> dict:
    fingerprints = inventory(source)
    if require_full and set(fingerprints) != set(TABLES):
        raise ValueError(
            f"Initial run requires all nine CSVs, missing {sorted(TABLES.keys() - fingerprints.keys())}"
        )
    batch_id = batch.isoformat()
    destination = lake / "bronze" / batch_id
    manifest = destination / "manifest.json"
    if manifest.is_file():
        prior = json.loads(manifest.read_text())
        if prior["sha256"] != fingerprints:
            raise ValueError(f"Batch {batch_id} already has different source content")
        return prior
    scratch = destination.with_name(f".{batch_id}-{uuid.uuid4().hex}")
    scratch.mkdir(parents=True)
    try:
        stamp = datetime.now(UTC)
        counts = {}
        for name in fingerprints:
            path = source / TABLES[name].filename(name)
            counts[name] = land_file(
                path, scratch / f"{name}.parquet", name, batch_id, stamp
            )
        if inventory(source) != fingerprints:
            raise ValueError(f"Batch {batch_id} source changed during landing")
        result = {
            "batch": batch_id,
            "ingested_at": stamp.isoformat(),
            "sha256": fingerprints,
            "rows": counts,
        }
        (scratch / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
        scratch.rename(destination)
        return result
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)
