import sqlite3
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "olist.db"
SQL_PATH = BASE_DIR / "sql" / "02_basic_checks.sql"

conn = sqlite3.connect(DB_PATH)

sql_script = SQL_PATH.read_text(encoding="utf-8")

queries = [query.strip() for query in sql_script.split(";") if query.strip()]

for i, query in enumerate(queries, start=1):
    print(f"\n--- Query {i} ---")
    df = pd.read_sql_query(query, conn)
    print(df.to_string(index=False))

conn.close()