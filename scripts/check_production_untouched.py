"""Confirm production still has no cafe tables. Read-only."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env


def main():
    load_env(ROOT / ".env", override=True)
    print("prod_branch", os.environ.get("NEON_BRANCH"))
    print("prod_branch_id", os.environ.get("NEON_BRANCH_ID"))
    import psycopg

    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    with psycopg.connect(url, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            print("prod_select_1", cur.fetchone()[0])
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema='public'
                ORDER BY table_name
                """
            )
            tables = [row[0] for row in cur.fetchall()]
    print("prod_tables", ",".join(tables) if tables else "(none)")


if __name__ == "__main__":
    main()
