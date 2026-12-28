"""Count SQLite rows without writing to the database."""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "cafe.db"


def main():
    print("sqlite_exists", PATH.is_file())
    if not PATH.is_file():
        return
    stat = PATH.stat()
    print("sqlite_size", stat.st_size)
    print("sqlite_mtime", int(stat.st_mtime))
    conn = sqlite3.connect(f"file:{PATH.as_posix()}?mode=ro", uri=True)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        total = 0
        for table in tables:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            total += count
            print(table, count)
        print("sqlite_rows_total", total)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
