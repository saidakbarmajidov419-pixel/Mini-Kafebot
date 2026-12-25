"""Copy local SQLite data into an empty PostgreSQL database.

This script does not run on deploy. Run it only after you confirm the move.
It never deletes data/cafe.db.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TABLES = [
    "admins",
    "staff",
    "sessions",
    "cafe",
    "dishes",
    "tables",
    "orders",
    "order_items",
    "receipts",
    "salary_payments",
    "events",
    "notifications",
    "counters",
    "expenses",
]


def main():
    if os.environ.get("CONFIRM_DATA_MOVE") != "yes":
        raise SystemExit("Set CONFIRM_DATA_MOVE=yes after you decide to copy data.")
    source = os.environ.get("CAFE_DB") or str(ROOT / "data" / "cafe.db")
    target = (os.environ.get("DATABASE_URL") or "").strip()
    if not Path(source).is_file():
        raise SystemExit("SQLite file was not found.")
    if not target.startswith(("postgres://", "postgresql://")):
        raise SystemExit("DATABASE_URL must point to PostgreSQL.")

    os.environ["CAFE_DB"] = source
    os.environ.pop("DATABASE_URL", None)
    import db
    import sqlite3

    db.init()
    src = sqlite3.connect(source)
    src.row_factory = sqlite3.Row

    os.environ.pop("CAFE_DB", None)
    os.environ["DATABASE_URL"] = target
    import importlib
    import store

    importlib.reload(store)
    importlib.reload(db)
    db.init()

    with db.connect() as dest:
        existing = dest.execute("SELECT COUNT(*) AS c FROM staff").fetchone()["c"]
        if existing:
            raise SystemExit("PostgreSQL already has staff rows. Copy stopped.")
        for table in TABLES:
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
            if not rows:
                continue
            columns = rows[0].keys()
            names = ", ".join(columns)
            marks = ", ".join("?" for _ in columns)
            for row in rows:
                dest.execute(
                    f"INSERT INTO {table}({names}) VALUES ({marks})",
                    tuple(row[name] for name in columns),
                )
            print(table, len(rows))
        if store.using_postgres():
            for table in ("admins", "staff", "dishes", "tables", "orders", "order_items", "receipts", "salary_payments", "events", "notifications", "expenses"):
                dest.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1), true)"
                )
    src.close()
    print("Copy finished. The SQLite file was left unchanged.")


if __name__ == "__main__":
    main()
