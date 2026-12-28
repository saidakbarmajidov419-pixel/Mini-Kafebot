"""Count production rows without printing secrets."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env

TABLES = [
    "admins",
    "staff",
    "sessions",
    "cafe",
    "dishes",
    "tables",
    "orders",
    "receipts",
    "expenses",
]


def main():
    load_env(ROOT / ".env", override=True)
    print("prod_branch", os.environ.get("NEON_BRANCH"))
    import psycopg

    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    with psycopg.connect(url, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            for table in TABLES:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(table, cur.fetchone()[0])
            cur.execute("SELECT login FROM admins ORDER BY id")
            print("admin_logins", ",".join(row[0] for row in cur.fetchall()) or "(none)")


if __name__ == "__main__":
    main()
