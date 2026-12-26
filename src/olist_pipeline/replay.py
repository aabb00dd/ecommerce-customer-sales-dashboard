"""Prepare a deterministic historical inbox from the Olist snapshot."""

import csv
import hashlib
import shutil
import uuid
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path

from .bronze import read_header
from .contracts import TABLES

EVENTS = {"orders", "order_items", "order_payments", "order_reviews"}


def source_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def arrival(
    name: str, record: dict[str, str], purchases: dict[str, date], bootstrap: date
) -> date:
    order = record["order_id"]
    purchase = purchases.get(order, bootstrap)
    if name == "order_reviews":
        event = source_date(record["review_answer_timestamp"]) or source_date(
            record["review_creation_date"]
        )
        return max(purchase, event) if event else purchase
    if name in {"order_items", "order_payments"}:
        # Keep a reproducible subset of child events three days behind their parent.
        token = hashlib.sha256(f"{name}:{order}".encode()).digest()[0]
        return purchase + timedelta(days=3) if token < 13 else purchase
    return purchase


def replay(source: Path, inbox: Path, bootstrap: date, through: date) -> dict[str, int]:
    if through < bootstrap or (through - bootstrap).days > 31:
        raise ValueError(
            "Choose a replay window of zero to 31 daily batches after bootstrap"
        )
    if inbox.exists():
        raise FileExistsError(f"Replay destination already exists: {inbox}")
    scratch = inbox.with_name(f".{inbox.name}-{uuid.uuid4().hex}")
    scratch.mkdir(parents=True)
    counts = {}
    try:
        purchases = {}
        with (source / TABLES["orders"].filename("orders")).open(
            encoding="utf-8-sig", newline=""
        ) as stream:
            for row in csv.DictReader(stream):
                if day := source_date(row["order_purchase_timestamp"]):
                    purchases[row["order_id"]] = day
        for name, table in TABLES.items():
            filename = table.filename(name)
            folder = scratch / bootstrap.isoformat()
            folder.mkdir(exist_ok=True)
            with (
                (source / filename).open(encoding="utf-8-sig", newline="") as stream,
                ExitStack() as stack,
            ):
                reader = csv.reader(stream, strict=True)
                header = read_header(reader, name)
                writers = {}
                for index, values in enumerate(reader, 1):
                    if len(values) != len(header):
                        raise ValueError(
                            f"{filename}: wrong field count at record {index}"
                        )
                    record = dict(zip(header, values, strict=True))
                    day = (
                        max(arrival(name, record, purchases, bootstrap), bootstrap)
                        if name in EVENTS
                        else bootstrap
                    )
                    if day > through:
                        continue
                    if day not in writers:
                        folder = scratch / day.isoformat()
                        folder.mkdir(exist_ok=True)
                        output = stack.enter_context(
                            (folder / filename).open("w", encoding="utf-8", newline="")
                        )
                        writers[day] = csv.writer(output)
                        writers[day].writerow(header)
                    writers[day].writerow(values)
                    key = day.isoformat()
                    counts[key] = counts.get(key, 0) + 1
                if bootstrap not in writers:
                    path = scratch / bootstrap.isoformat() / filename
                    with path.open("w", encoding="utf-8", newline="") as output:
                        csv.writer(output).writerow(header)
        for folder in scratch.iterdir():
            (folder / "_READY").touch()
        scratch.rename(inbox)
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)
    return counts
