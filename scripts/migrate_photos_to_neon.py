"""Copy local dish photos to Neon Object Storage and update database URLs.

This script does not run on deploy. Original files are kept.
Already migrated Neon URLs and /api/media paths are skipped.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env, require_not_production_unless_confirmed, require_staging


def main():
    env_file = os.environ.get("CAFE_ENV_FILE") or ".env"
    load_env(ROOT / env_file, override=True)
    if os.environ.get("CONFIRM_PHOTO_MOVE") != "yes":
        raise SystemExit("Set CONFIRM_PHOTO_MOVE=yes after you decide to copy photos.")
    name = require_not_production_unless_confirmed("CONFIRM_PRODUCTION_PHOTO_MOVE")
    if name == "staging":
        require_staging("photo-move")
    os.environ["MEDIA_STORAGE"] = "neon"
    import db
    import media

    if not media.neon_configured():
        raise SystemExit("Neon Object Storage variables are missing.")
    db.init()
    log_path = ROOT / "data" / "photo-migrate.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    moved = skipped = missing = failed = 0
    with db.connect() as conn:
        rows = conn.execute("SELECT id, photo, photo_public_id FROM dishes").fetchall()
        for row in rows:
            photo = (row["photo"] or "").strip()
            if photo.startswith("https://") or photo.startswith("/api/media/"):
                skipped += 1
                continue
            if not photo.startswith("/img/dishes/"):
                skipped += 1
                continue
            path = ROOT / "public" / photo.lstrip("/")
            if not path.is_file():
                missing += 1
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"missing dish={row['id']} path={photo}\n")
                continue
            try:
                url, object_key = media.store_bytes(row["id"], path.read_bytes())
                conn.execute(
                    "UPDATE dishes SET photo=?, photo_public_id=? WHERE id=?",
                    (url, object_key, row["id"]),
                )
                moved += 1
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"moved dish={row['id']} key={object_key}\n")
            except Exception as exc:
                failed += 1
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"failed dish={row['id']} error={type(exc).__name__}\n")
    print(f"moved={moved} skipped={skipped} missing={missing} failed={failed}")
    print("Original files were left in place.")


if __name__ == "__main__":
    main()
