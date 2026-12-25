"""Copy local dish photos to Cloudinary and update database URLs.

This script does not run on deploy. Original files are kept.
Already migrated https URLs are skipped.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    if os.environ.get("CONFIRM_PHOTO_MOVE") != "yes":
        raise SystemExit("Set CONFIRM_PHOTO_MOVE=yes after you decide to copy photos.")
    os.environ["MEDIA_STORAGE"] = "cloudinary"
    import db
    import media

    if not media.cloudinary_configured():
        raise SystemExit("Cloudinary variables are missing.")
    db.init()
    log_path = ROOT / "data" / "photo-migrate.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    moved = skipped = missing = failed = 0
    with db.connect() as conn:
        rows = conn.execute("SELECT id, photo, photo_public_id FROM dishes").fetchall()
        for row in rows:
            photo = (row["photo"] or "").strip()
            if photo.startswith("https://res.cloudinary.com/"):
                skipped += 1
                continue
            if not photo.startswith("/img/dishes/"):
                skipped += 1
                continue
            path = ROOT / "public" / photo.lstrip("/")
            if not path.is_file():
                missing += 1
                log_path.write_text("", encoding="utf-8") if not log_path.exists() else None
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"missing dish={row['id']} path={photo}\n")
                continue
            raw = path.read_bytes()
            ext = path.suffix.lstrip(".").lower()
            if ext == "jpeg":
                ext = "jpg"
            try:
                url, public_id = media.upload_cloudinary(row["id"], raw, ext)
                conn.execute(
                    "UPDATE dishes SET photo=?, photo_public_id=? WHERE id=?",
                    (url, public_id, row["id"]),
                )
                moved += 1
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"moved dish={row['id']}\n")
            except Exception as exc:
                failed += 1
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(f"failed dish={row['id']} error={type(exc).__name__}\n")
    print(f"moved={moved} skipped={skipped} missing={missing} failed={failed}")
    print("Original files were left in place.")


if __name__ == "__main__":
    main()
