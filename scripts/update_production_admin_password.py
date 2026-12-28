"""Update the production admin password hash from .env. Prints no secrets."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env


def main():
    load_env(ROOT / ".env", override=True)
    if (os.environ.get("NEON_BRANCH") or "").strip().lower() != "production":
        raise SystemExit("Refusing to update password: .env is not production.")
    login = (os.environ.get("ADMIN_LOGIN") or "admin").strip() or "admin"
    password = os.environ.get("ADMIN_PASSWORD") or ""
    if len(password) < 4:
        raise SystemExit("ADMIN_PASSWORD is missing or too short.")

    os.environ["APP_ENV"] = "production"
    os.environ["MEDIA_STORAGE"] = "neon"
    os.environ.pop("CAFE_DB", None)
    import db

    with db.connect() as conn:
        row = conn.execute("SELECT id FROM admins ORDER BY id LIMIT 1").fetchone()
        if not row:
            raise SystemExit("Production admin was not found.")
        conn.execute(
            "UPDATE admins SET login=?, password_hash=? WHERE id=?",
            (login, db.hash_password(password), row["id"]),
        )
        conn.execute("DELETE FROM sessions WHERE kind='admin' AND user_id=?", (row["id"],))
    print("admin_login", login)
    print("password_updated", "yes")
    print("sessions_cleared", "yes")


if __name__ == "__main__":
    main()
