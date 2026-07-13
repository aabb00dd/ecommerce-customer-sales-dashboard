import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "olist.db"
SQL_PATH = BASE_DIR / "sql" / "04_create_dashboard_view.sql"

conn = sqlite3.connect(DB_PATH)

with open(SQL_PATH, "r", encoding="utf-8") as file:
    sql_script = file.read()

conn.executescript(sql_script)
conn.close()

print("Dashboard view created successfully.")