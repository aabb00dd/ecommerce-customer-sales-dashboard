"""Create the dashboard views over the Olist database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "olist.db"
SQL_PATH = Path(__file__).with_name("04_create_dashboard_view.sql")


def create_views(database: Path) -> None:
    with closing(
        sqlite3.connect(f"{database.resolve().as_uri()}?mode=rw", uri=True)
    ) as conn:
        with conn:
            conn.executescript(SQL_PATH.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DB_PATH)
    args = parser.parse_args()
    create_views(args.database)
    print("Dashboard views created successfully.")


if __name__ == "__main__":
    main()
