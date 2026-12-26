"""Transactional Silver merges, quality event storage, and Gold publication."""

from datetime import date
from pathlib import Path
from uuid import UUID

import pyarrow.parquet as pq
from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from .contracts import TABLES, Table

PG_TYPES = {
    "integer": "integer",
    "nonnegative": "integer",
    "score": "integer",
    "money": "numeric(16,2)",
    "latitude": "numeric(12,8)",
    "longitude": "numeric(12,8)",
    "timestamp": "timestamp without time zone",
}


def initialize(connection: Connection, operations: Path) -> None:
    with connection.transaction():
        connection.execute(operations.read_text())
        for name, table in TABLES.items():
            columns = [
                sql.SQL("{} {}{}").format(
                    sql.Identifier(column.name),
                    sql.SQL(PG_TYPES.get(column.kind, "text")),
                    sql.SQL(" not null" if column.required else ""),
                )
                for column in table.columns
            ]
            if name == "geolocation":
                columns.append(sql.SQL("observation_id text not null"))
            definitions = sql.SQL(", ").join(columns)
            keys = sql.SQL(", ").join(map(sql.Identifier, table.keys))
            connection.execute(
                sql.SQL(
                    "create table if not exists silver.{} "
                    "({}, source_batch date not null, source_row bigint not null, primary key ({}))"
                ).format(sql.Identifier(name), definitions, keys)
            )


def merge_table(
    connection: Connection, path: Path, name: str, table: Table, batch: date
) -> dict[str, int]:
    fields = [column.name for column in table.columns]
    if name == "geolocation":
        fields.append("observation_id")
    columns = sql.SQL(", ").join(
        map(sql.Identifier, [*fields, "source_batch", "source_row"])
    )
    target = sql.Identifier("silver", name)
    connection.execute(
        sql.SQL("create temporary table incoming (like {}) on commit drop").format(
            target
        )
    )
    parquet = pq.ParquetDataset(path)
    stats = {"input": 0, "valid": 0, "rejected": 0, "duplicates": 0, "warnings": 0}
    with connection.cursor().copy(
        sql.SQL("copy incoming ({}) from stdin").format(columns)
    ) as copy:
        for fragment in parquet.fragments:
            for chunk in fragment.to_batches(batch_size=8192):
                for record in chunk.to_pylist():
                    stats["input"] += 1
                    if record["_reasons"]:
                        stats["rejected"] += 1
                        stats["duplicates"] += int(
                            record["_reasons"] == "duplicate_key"
                        )
                    else:
                        stats["valid"] += 1
                        copy.write_row(
                            [
                                *(record[field] for field in fields),
                                batch,
                                record["_source_row"],
                            ]
                        )
                    stats["warnings"] += int(bool(record["_warnings"]))

    if stats["rejected"] or stats["warnings"]:
        with connection.cursor().copy(
            "copy pipeline_ops.record_issue (batch_date, source_table, source_row, severity, codes) from stdin"
        ) as copy:
            for fragment in parquet.fragments:
                for chunk in fragment.to_batches(
                    columns=["_source_row", "_reasons", "_warnings"], batch_size=8192
                ):
                    for record in chunk.to_pylist():
                        for field, severity in (
                            ("_reasons", "rejected"),
                            ("_warnings", "warning"),
                        ):
                            if record[field]:
                                copy.write_row(
                                    (
                                        batch,
                                        name,
                                        record["_source_row"],
                                        severity,
                                        record[field],
                                    )
                                )

    key_names = sql.SQL(", ").join(map(sql.Identifier, table.keys))
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = excluded.{}").format(sql.Identifier(field), sql.Identifier(field))
        for field in [*fields, "source_batch", "source_row"]
        if field not in table.keys
    )
    existing = connection.execute(
        sql.SQL("select count(*) from incoming join {} using ({})").format(
            target, key_names
        )
    ).fetchone()[0]
    merge = connection.execute(
        sql.SQL(
            "insert into {} as current ({}) select {} from incoming "
            "on conflict ({}) do update set {} where excluded.source_batch > current.source_batch"
        ).format(target, columns, columns, key_names, assignments)
    )
    stats["existing_keys"] = existing
    stats["applied"] = merge.rowcount
    stats["older_keys_ignored"] = stats["valid"] - merge.rowcount
    connection.execute("drop table incoming")
    return stats


def apply_silver(
    connection: Connection,
    path: Path,
    batch: date,
    manifest: dict,
    fingerprint: str,
    backfill: bool,
) -> None:
    with connection.transaction():
        summary = {}
        for name, row_count in manifest["rows"].items():
            stats = merge_table(connection, path / name, name, TABLES[name], batch)
            if stats["input"] != row_count:
                raise ValueError(f"{name}: Bronze and Silver row counts differ")
            summary[name] = stats
        volume_warnings = []
        if not backfill:
            for name in ("orders", "order_items", "order_payments", "order_reviews"):
                count = summary.get(name, {}).get("input", 0)
                baseline = connection.execute(
                    """
                    select count(*), percentile_cont(0.5) within group (order by volume)
                    from (
                        select coalesce((quality -> 'tables' -> %s ->> 'input')::int, 0) as volume
                        from pipeline_ops.batch
                        where stage = 'published' and not is_backfill and batch_date < %s
                        order by batch_date desc limit 14
                    ) as recent
                    """,
                    (name, batch),
                ).fetchone()
                observations, median = baseline
                if (
                    observations >= 3
                    and median > 0
                    and not median * 0.4 <= count <= median * 2.5
                ):
                    volume_warnings.append(
                        {"table": name, "input": count, "median": median}
                    )
        connection.execute(
            "insert into pipeline_ops.batch values (%s, %s, 'silver', %s, %s, null)",
            (
                batch,
                fingerprint,
                backfill,
                Jsonb({"tables": summary, "volume_warnings": volume_warnings}),
            ),
        )


def publish(
    connection: Connection, batch: date, attempt: UUID, reader_role: str | None
) -> dict:
    # Gold consists of tables. Any downstream dependencies on old relations fail the release
    # rather than being dropped, except for objects inside the previous Gold schema.
    with connection.transaction():
        connection.execute("set local lock_timeout = '10s'")
        pending = dict(
            connection.execute(
                "select source_table, count(*) from gold_build.dq_relationships group by 1"
            )
        )
        reconciliation = connection.execute(
            "select to_jsonb(metrics) from gold_build.kpi_reconciliation metrics"
        ).fetchone()[0]
        exceptions = connection.execute(
            """
            with paid as (
                select order_id, sum(payment_value) as paid
                from gold_build.fact_payments group by order_id
            ), checks as (
                select count(*) filter (
                           where abs(coalesce(paid.paid, 0) - o.item_total) > 0.01
                       ) as payment_difference_orders,
                       count(*) filter (
                           where o.order_status = 'delivered' and o.delivery_days is null
                       ) as unknown_delivery_duration,
                       count(*) filter (
                           where o.order_status = 'delivered' and o.delivered_on_time is null
                       ) as unknown_delivery_timeliness
                from gold_build.fact_orders o left join paid using (order_id)
            )
            select to_jsonb(checks) from checks
            """
        ).fetchone()[0]
        if connection.execute("select to_regnamespace('gold')").fetchone()[0]:
            connection.execute("alter schema gold rename to gold_retired")
            # All relations in a release are independent tables.
            for (name,) in connection.execute(
                "select tablename from pg_tables where schemaname = 'gold_retired'"
            ).fetchall():
                connection.execute(
                    sql.SQL("drop table gold_retired.{}").format(sql.Identifier(name))
                )
            connection.execute("drop schema gold_retired")
        connection.execute("alter schema gold_build rename to gold")
        if reader_role:
            role = sql.Identifier(reader_role)
            connection.execute(sql.SQL("grant usage on schema gold to {}").format(role))
            connection.execute(
                sql.SQL("grant select on all tables in schema gold to {}").format(role)
            )
        quality = connection.execute(
            """
            update pipeline_ops.batch
            set stage = 'published', published_at = now(),
                quality = quality || %s
            where batch_date = %s
            returning quality
            """,
            (
                Jsonb(
                    {
                        "pending_relationships": pending,
                        "reconciliation": reconciliation,
                        "exceptions": exceptions,
                    }
                ),
                batch,
            ),
        ).fetchone()[0]
        connection.execute(
            "update pipeline_ops.attempt set status='succeeded', step='publish', finished_at=now() where attempt_id=%s",
            (attempt,),
        )
        return quality
