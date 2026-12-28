"""Inspect staging schema without printing secrets."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging

TABLES = [
    "schema_migrations",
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


def connect():
    import psycopg

    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return psycopg.connect(url, connect_timeout=15)


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("schema-inspect")
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            print("select_1", cur.fetchone()[0])
            for table in TABLES:
                cur.execute(
                    """
                    SELECT column_name, data_type, is_nullable, column_default
                    FROM information_schema.columns
                    WHERE table_schema='public' AND table_name=%s
                    ORDER BY ordinal_position
                    """,
                    (table,),
                )
                cols = cur.fetchall()
                print("TABLE", table, "created", "yes" if cols else "no", "ncols", len(cols))
                print("COLUMNS", table, ",".join(row[0] for row in cols))
            cur.execute(
                """
                SELECT indexname
                FROM pg_indexes
                WHERE schemaname='public'
                ORDER BY indexname
                """
            )
            print("INDEXES", ",".join(row[0] for row in cur.fetchall()))
            cur.execute(
                """
                SELECT tc.table_name, tc.constraint_type, tc.constraint_name
                FROM information_schema.table_constraints tc
                WHERE tc.table_schema='public'
                ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name
                """
            )
            for row in cur.fetchall():
                print("CONSTRAINT", row[0], row[1], row[2])
            cur.execute(
                """
                SELECT
                  tc.table_name,
                  kcu.column_name,
                  ccu.table_name AS foreign_table,
                  ccu.column_name AS foreign_column
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage ccu
                  ON ccu.constraint_name = tc.constraint_name
                WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema='public'
                ORDER BY tc.table_name, kcu.column_name
                """
            )
            for row in cur.fetchall():
                print("FK", row[0], row[1], "->", row[2], row[3])
            cur.execute("SELECT version FROM schema_migrations ORDER BY version")
            print("MIGRATIONS", ",".join(row[0] for row in cur.fetchall()))
            cur.execute("SELECT COUNT(*) FROM schema_migrations")
            print("MIGRATION_ROWS", cur.fetchone()[0])


if __name__ == "__main__":
    main()
