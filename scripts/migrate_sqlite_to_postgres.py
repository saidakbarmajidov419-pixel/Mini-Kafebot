"""Copy local SQLite data into PostgreSQL.

Default mode is dry-run. The SQLite file is never modified or deleted.
A real copy needs --apply and CONFIRM_DATA_MOVE=yes.
Admin password hashes and session tokens are copied only with CONFIRM_SECRETS_MOVE=yes.
"""

import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env as load_env_file
from neon_guard import require_identified_branch, require_not_production_unless_confirmed, require_staging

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
SECRET_TABLES = {"admins", "sessions"}
ID_TABLES = [
    "admins",
    "staff",
    "dishes",
    "tables",
    "orders",
    "order_items",
    "receipts",
    "salary_payments",
    "events",
    "notifications",
    "expenses",
]


def load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def database_url():
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def sqlite_path():
    return Path(os.environ.get("CAFE_DB") or (ROOT / "data" / "cafe.db"))


def sqlite_counts(path):
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        existing = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        counts = {}
        columns = {}
        for table in TABLES:
            if table not in existing:
                counts[table] = None
                columns[table] = []
                continue
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            columns[table] = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
        return counts, columns
    finally:
        conn.close()


def postgres_state(url):
    import psycopg

    with psycopg.connect(url, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
                """
            )
            tables = [row[0] for row in cur.fetchall()]
            counts = {}
            columns = {}
            for table in TABLES:
                if table not in tables:
                    counts[table] = None
                    columns[table] = []
                    continue
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                counts[table] = cur.fetchone()[0]
                cur.execute(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (table,),
                )
                columns[table] = [row[0] for row in cur.fetchall()]
    return tables, counts, columns


def copy_tables(include_secrets):
    return [table for table in TABLES if include_secrets or table not in SECRET_TABLES]


def sqlite_analysis(path):
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        notes = []
        dish_names = [row["name_tg"] or "" for row in conn.execute("SELECT name_tg FROM dishes")]
        tajik = any(any(ch in name for ch in "ӯҳқғҷӣҶҲҚҒӮ") or "ӯ" in name.lower() for name in dish_names)
        russian = any(any("А" <= ch <= "я" or ch in "Ёё" for ch in name) for name in dish_names)
        notes.append(("encoding_tajik", "yes" if tajik or dish_names else "no"))
        notes.append(("encoding_russian", "yes" if russian or dish_names else "no"))
        sample_dates = []
        for table, column in (("orders", "created_at"), ("receipts", "created_at"), ("expenses", "created_at")):
            row = conn.execute(f"SELECT {column} AS v FROM {table} WHERE {column} IS NOT NULL LIMIT 1").fetchone()
            if row:
                sample_dates.append(str(row["v"]))
        notes.append(("dates_text", "yes" if sample_dates else "empty"))
        money = conn.execute("SELECT price_minor FROM dishes LIMIT 1").fetchone()
        notes.append(("money_integer", "yes" if money is None or isinstance(money["price_minor"], int) else "no"))
        active = conn.execute("SELECT active FROM dishes LIMIT 1").fetchone()
        notes.append(("boolean_as_int", "yes" if active is None or active["active"] in (0, 1) else "no"))
        null_telegram = conn.execute("SELECT COUNT(*) FROM staff WHERE telegram_user_id IS NULL").fetchone()[0]
        notes.append(("null_telegram", str(null_telegram)))
        broken_orders = conn.execute(
            "SELECT COUNT(*) FROM orders o LEFT JOIN tables t ON t.id = o.table_id WHERE t.id IS NULL"
        ).fetchone()[0]
        broken_items = conn.execute(
            "SELECT COUNT(*) FROM order_items i LEFT JOIN orders o ON o.id = i.order_id WHERE o.id IS NULL"
        ).fetchone()[0]
        notes.append(("sqlite_fk_orders", str(broken_orders)))
        notes.append(("sqlite_fk_items", str(broken_items)))
        hashes = [row["password_hash"] or "" for row in conn.execute("SELECT password_hash FROM admins")]
        hash_ok = all(":" in item and len(item) > 20 for item in hashes) if hashes else True
        notes.append(("password_hash_format", "ok" if hash_ok else "unexpected"))
        notes.append(("sessions_count", str(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])))
        photos = list(conn.execute("SELECT photo, photo_public_id FROM dishes"))
        local_photos = sum(1 for row in photos if str(row["photo"] or "").startswith("/img/"))
        neon_photos = sum(1 for row in photos if str(row["photo"] or "").startswith("/api/media/") or str(row["photo_public_id"] or ""))
        notes.append(("local_photos", str(local_photos)))
        notes.append(("object_keys", str(neon_photos)))
        dup_staff = conn.execute("SELECT COUNT(*) FROM (SELECT name, COUNT(*) c FROM staff GROUP BY name HAVING c > 1)").fetchone()[0]
        notes.append(("duplicate_staff_names", str(dup_staff)))
        return notes
    finally:
        conn.close()


def dry_run():
    name, branch_id = require_identified_branch()
    if name == "staging":
        require_staging("dry-run")
    source = sqlite_path()
    print("mode", "dry-run")
    print("branch", name)
    print("branch_id", branch_id)
    print("sqlite_exists", source.is_file())
    if not source.is_file():
        raise SystemExit("SQLite file was not found.")
    src_counts, src_columns = sqlite_counts(source)
    total = sum(value or 0 for value in src_counts.values())
    print("sqlite_rows_total", total)
    if total == 0:
        print("SQLite is empty. Data copy is not required.")
        return
    url = database_url()
    if not url.startswith("postgresql://"):
        raise SystemExit("DATABASE_URL must point to PostgreSQL.")
    tables, dest_counts, dest_columns = postgres_state(url)
    print("postgres_tables", ",".join(tables) if tables else "(none)")
    missing = [table for table in TABLES if table not in tables]
    if missing:
        print("postgres_schema", "missing", ",".join(missing))
        print("Apply migrations on a test branch before any data copy.")
    else:
        print("postgres_schema", "ready")
    include_secrets = os.environ.get("CONFIRM_SECRETS_MOVE") == "yes"
    print("TABLE_PLAN")
    for table in TABLES:
        sqlite_n = src_counts[table] or 0
        postgres_n = dest_counts[table]
        skipped = 0
        reason = "ready"
        will_copy = sqlite_n
        if table in SECRET_TABLES and not include_secrets:
            will_copy = 0
            skipped = sqlite_n
            reason = "secrets_need_CONFIRM_SECRETS_MOVE"
        elif table in ("sessions",):
            will_copy = 0
            skipped = sqlite_n
            reason = "live_sessions_should_not_move"
        elif postgres_n:
            will_copy = 0
            skipped = sqlite_n
            reason = "staging_already_has_test_rows"
        print(
            "table",
            table,
            "sqlite",
            src_counts[table],
            "postgres",
            dest_counts[table],
            "copy",
            will_copy,
            "skipped",
            skipped,
            "reason",
            reason,
        )
        if src_columns[table] and dest_columns[table]:
            missing_cols = [col for col in src_columns[table] if col not in dest_columns[table]]
            extra_cols = [col for col in dest_columns[table] if col not in src_columns[table]]
            if missing_cols:
                print("missing_columns", table, ",".join(missing_cols))
            if extra_cols:
                print("extra_columns", table, ",".join(extra_cols))
    print("IMPORT_ORDER", ",".join(TABLES))
    print("PRESERVE_IDS", ",".join(ID_TABLES))
    print("SEQUENCES", "setval after copy")
    print("RERUN", "blocked if staff rows already exist")
    for key, value in sqlite_analysis(source):
        print(key, value)
    print("SQLite was opened read-only. No rows were copied.")


def apply_copy():
    if os.environ.get("CONFIRM_DATA_MOVE") != "yes":
        raise SystemExit("Set CONFIRM_DATA_MOVE=yes after you decide to copy data.")
    name = require_not_production_unless_confirmed("CONFIRM_PRODUCTION_DATA_MOVE")
    if name == "staging" and os.environ.get("CONFIRM_STAGING_DATA_MOVE") != "yes":
        raise SystemExit("Staging data copy of real SQLite rows needs CONFIRM_STAGING_DATA_MOVE=yes.")
    if name == "staging":
        require_staging("data-copy")
    source = sqlite_path()
    if not source.is_file():
        raise SystemExit("SQLite file was not found.")
    url = database_url()
    if not url.startswith("postgresql://"):
        raise SystemExit("DATABASE_URL must point to PostgreSQL.")

    src_counts, src_columns = sqlite_counts(source)
    if sum(value or 0 for value in src_counts.values()) == 0:
        print("SQLite is empty. Data copy is not required.")
        return

    import psycopg

    include_secrets = os.environ.get("CONFIRM_SECRETS_MOVE") == "yes"
    tables = copy_tables(include_secrets)
    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    try:
        with psycopg.connect(url, connect_timeout=15) as dest:
            with dest.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM staff")
                if cur.fetchone()[0]:
                    raise SystemExit("PostgreSQL already has staff rows. Copy stopped.")
                for table in tables:
                    rows = src.execute(f"SELECT * FROM {table}").fetchall()
                    if not rows:
                        print(table, 0)
                        continue
                    columns = list(rows[0].keys())
                    names = ", ".join(columns)
                    marks = ", ".join(["%s"] * len(columns))
                    sql = f"INSERT INTO {table}({names}) VALUES ({marks})"
                    for row in rows:
                        cur.execute(sql, tuple(row[name] for name in columns))
                    print(table, len(rows))
                for table in ID_TABLES:
                    if table not in tables:
                        continue
                    cur.execute(
                        "SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE((SELECT MAX(id) FROM "
                        + table
                        + "), 1), true)",
                        (table,),
                    )
                dest.commit()
                print("verify")
                for table in tables:
                    cur.execute(f"SELECT COUNT(*) FROM {table}")
                    dest_count = cur.fetchone()[0]
                    print(table, "sqlite", src_counts[table], "postgres", dest_count)
                    if dest_count != src_counts[table]:
                        raise SystemExit(("count mismatch", table))
                cur.execute(
                    """
                    SELECT COUNT(*) FROM orders o
                    LEFT JOIN tables t ON t.id = o.table_id
                    WHERE t.id IS NULL
                    """
                )
                if cur.fetchone()[0]:
                    raise SystemExit("Broken order/table links.")
                cur.execute(
                    """
                    SELECT COUNT(*) FROM order_items i
                    LEFT JOIN orders o ON o.id = i.order_id
                    WHERE o.id IS NULL
                    """
                )
                if cur.fetchone()[0]:
                    raise SystemExit("Broken order item links.")
    finally:
        src.close()
    print("Copy finished. The SQLite file was left unchanged.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()
    load_env_file(ROOT / args.env_file, override=True)
    if args.apply and args.dry_run:
        raise SystemExit("Use either --dry-run or --apply.")
    if args.apply:
        apply_copy()
        return
    dry_run()


if __name__ == "__main__":
    main()
