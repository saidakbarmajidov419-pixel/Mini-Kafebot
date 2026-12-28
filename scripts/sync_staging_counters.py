"""Raise staging counters to current max ids. Staging only."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("counter-sync")
    import psycopg

    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    with psycopg.connect(url, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM orders")
            max_order = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM receipts")
            max_receipt = cur.fetchone()[0]
            cur.execute("UPDATE counters SET value=%s WHERE name='order' AND value < %s", (max_order, max_order))
            cur.execute("UPDATE counters SET value=%s WHERE name='receipt' AND value < %s", (max_receipt, max_receipt))
        conn.commit()
    print("max_order", max_order)
    print("max_receipt", max_receipt)
    print("counters_synced", "PASS")


if __name__ == "__main__":
    main()
