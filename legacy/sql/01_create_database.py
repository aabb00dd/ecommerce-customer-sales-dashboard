"""Load locally obtained Olist CSVs into a SQLite database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "database" / "olist.db"

FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}
# Key constraints guarantee that the dimension joins preserve order-item grain.
KEYS = {
    "customers": "customer_id",
    "order_items": "order_id, order_item_id",
    "orders": "order_id",
    "products": "product_id",
    "sellers": "seller_id",
    "category_translation": "product_category_name",
}


def create_database(raw_dir: Path, database: Path) -> None:
    missing = [name for name in FILES.values() if not (raw_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing Olist CSV files in {raw_dir}: {', '.join(missing)}"
        )

    database.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=database.parent) as temp_dir:
        staged = Path(temp_dir) / database.name
        with closing(sqlite3.connect(staged)) as conn:
            for table, filename in FILES.items():
                rows = pd.read_csv(raw_dir / filename)
                rows.to_sql(table, conn, if_exists="fail", index=False)
                if table in KEYS:
                    conn.execute(
                        f"CREATE UNIQUE INDEX {table}_key ON {table} ({KEYS[table]})"
                    )
                print(f"Loaded {table}: {len(rows)} rows")
            conn.commit()
        staged.replace(database)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--database", type=Path, default=DB_PATH)
    args = parser.parse_args()
    create_database(args.raw_dir, args.database)
    print(f"Database created at {args.database}")


if __name__ == "__main__":
    main()
