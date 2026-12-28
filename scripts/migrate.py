"""Apply versioned PostgreSQL migrations.

Default mode is --check: list current tables and planned changes.
Nothing is created unless you pass --apply and the required confirmation.
"""

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env, require_identified_branch, require_not_production_unless_confirmed, require_staging


def database_url():
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def migration_files():
    return sorted(MIGRATIONS.glob("*.sql"))


def planned_objects(sql):
    tables = re.findall(r"CREATE TABLE IF NOT EXISTS\s+(\w+)", sql, re.I)
    indexes = re.findall(r"CREATE INDEX IF NOT EXISTS\s+(\w+)", sql, re.I)
    columns = {}
    for match in re.finditer(
        r"CREATE TABLE IF NOT EXISTS\s+(\w+)\s*\((.*?)\)\s*;",
        sql,
        re.I | re.S,
    ):
        name = match.group(1)
        cols = []
        depth = 0
        current = []
        for char in match.group(2):
            if char == "(":
                depth += 1
            elif char == ")":
                depth = max(0, depth - 1)
            if char == "," and depth == 0:
                line = "".join(current).strip()
                current = []
                if line and not line.upper().startswith(("PRIMARY", "UNIQUE", "CHECK", "FOREIGN", "CONSTRAINT")):
                    cols.append(line.split()[0])
                continue
            current.append(char)
        line = "".join(current).strip()
        if line and not line.upper().startswith(("PRIMARY", "UNIQUE", "CHECK", "FOREIGN", "CONSTRAINT")):
            cols.append(line.split()[0])
        columns[name] = cols
    return tables, indexes, columns


def connect():
    import psycopg

    url = database_url()
    if not url.startswith("postgresql://"):
        raise SystemExit("DATABASE_URL must point to PostgreSQL.")
    return psycopg.connect(url, connect_timeout=15)


def current_state(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name
            """
        )
        tables = [row[0] for row in cur.fetchall()]
        applied = []
        if "schema_migrations" in tables:
            cur.execute("SELECT version FROM schema_migrations ORDER BY version")
            applied = [row[0] for row in cur.fetchall()]
        columns = {}
        for table in tables:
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
    return tables, applied, columns


def check():
    files = migration_files()
    if not files:
        raise SystemExit("No migration files found.")
    name, branch_id = require_identified_branch()
    with connect() as conn:
        tables, applied, columns = current_state(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            print("select_1", cur.fetchone()[0])
    print("mode", "check")
    print("branch", name)
    print("branch_id", branch_id)
    print("existing_tables", ",".join(tables) if tables else "(none)")
    print("applied_versions", ",".join(applied) if applied else "(none)")
    for path in files:
        version = path.stem
        sql = path.read_text(encoding="utf-8")
        planned_tables, planned_indexes, planned_columns = planned_objects(sql)
        status = "applied" if version in applied else "pending"
        print("migration", version, status)
        for table in planned_tables:
            if table in tables:
                missing = [col for col in planned_columns.get(table, []) if col not in columns.get(table, [])]
                print("table", table, "exists", "missing_columns", ",".join(missing) if missing else "(none)")
            else:
                print("table", table, "will_create", "columns", ",".join(planned_columns.get(table, [])))
        for index in planned_indexes:
            print("index", index, "planned")
    print("No changes were applied.")


def apply():
    if os.environ.get("CONFIRM_MIGRATE") != "yes":
        raise SystemExit("Set CONFIRM_MIGRATE=yes after you decide to apply migrations.")
    name = require_not_production_unless_confirmed("CONFIRM_PRODUCTION_MIGRATE")
    if name == "staging":
        require_staging("migration")
    files = migration_files()
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                  version TEXT PRIMARY KEY,
                  applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute("SELECT version FROM schema_migrations")
            applied = {row[0] for row in cur.fetchall()}
            for path in files:
                version = path.stem
                if version in applied:
                    print("skip", version)
                    continue
                sql = path.read_text(encoding="utf-8")
                cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations(version) VALUES (%s) ON CONFLICT DO NOTHING",
                    (version,),
                )
                print("applied", version)
        conn.commit()
    print("Migrations finished.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()
    load_env(ROOT / args.env_file, override=True)
    if args.apply and args.check:
        raise SystemExit("Use either --check or --apply.")
    if args.apply:
        apply()
        return
    check()


if __name__ == "__main__":
    main()
