"""Confirm development uses SQLite and staging refuses SQLite fallback."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env


def reset_store():
    for name in list(sys.modules):
        if name in ("store", "db"):
            del sys.modules[name]


def main():
    load_env(ROOT / ".env", override=True)
    os.environ["APP_ENV"] = "development"
    os.environ.pop("CAFE_USE_NEON", None)
    os.environ.pop("CAFE_DB", None)
    reset_store()
    import store

    print("development_using_postgres", store.using_postgres())
    conn = store.open_connection()
    kind = type(conn).__module__
    print("development_connection", kind)
    conn.close()

    load_env(ROOT / ".env.staging", override=True)
    os.environ["APP_ENV"] = "staging"
    os.environ.pop("CAFE_DB", None)
    reset_store()
    import store as staging_store

    print("staging_using_postgres", staging_store.using_postgres())
    conn = staging_store.open_connection()
    print("staging_connection", type(conn).__name__)
    row = conn.execute("SELECT 1 AS n").fetchone()
    print("staging_select_1", row["n"] if row else None)
    conn.close()

    os.environ["DATABASE_URL"] = "postgresql://invalid:invalid@127.0.0.1:1/none"
    reset_store()
    import store as broken_store

    try:
        broken_store.open_connection()
        print("staging_unavailable", "FAIL")
    except RuntimeError as exc:
        print("staging_unavailable", "PASS" if str(exc) == "postgres_unavailable" else "FAIL", str(exc))

    os.environ["CAFE_DB"] = str(ROOT / "data" / "cafe.db")
    reset_store()
    import store as blocked_store

    try:
        blocked_store.using_postgres()
        print("staging_sqlite_blocked", "FAIL")
    except RuntimeError as exc:
        print("staging_sqlite_blocked", "PASS" if str(exc) == "sqlite_fallback_blocked" else "FAIL", str(exc))


if __name__ == "__main__":
    main()
