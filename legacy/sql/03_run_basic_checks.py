"""Run the SQL data checks against an existing Olist database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "olist.db"
SQL_PATH = Path(__file__).with_name("02_basic_checks.sql")


def run_checks(database: Path) -> None:
    queries = SQL_PATH.read_text(encoding="utf-8").split(";")
    with closing(
        sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)
    ) as conn:
        for index, query in enumerate(
            (query for query in queries if query.strip()), start=1
        ):
            print(f"\n--- Query {index} ---")
            print(pd.read_sql_query(query, conn).to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DB_PATH)
    args = parser.parse_args()
    run_checks(args.database)


if __name__ == "__main__":
    main()
