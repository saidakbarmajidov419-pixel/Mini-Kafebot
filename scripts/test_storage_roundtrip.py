"""Optional Object Storage round-trip. Writes only after explicit confirmation."""

import hashlib
import os
import secrets
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env as load_env_file
from neon_guard import require_staging


def load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main():
    env_file = os.environ.get("CAFE_ENV_FILE") or ".env.staging"
    load_env_file(ROOT / env_file, override=True)
    require_staging("storage-test")
    if os.environ.get("CONFIRM_STORAGE_TEST") != "yes":
        print("upload", "NOT RUN")
        print("reason", "Set CONFIRM_STORAGE_TEST=yes only after you allow a test object in the staging bucket.")
        return

    from PIL import Image
    import media

    image = Image.new("RGB", (24, 16), (40, 90, 160))
    raw_out = BytesIO()
    image.save(raw_out, format="JPEG", quality=90)
    prepared, _thumb = media.prepare_image(raw_out.getvalue())
    if prepared[:4] != b"RIFF" or prepared[8:12] != b"WEBP":
        raise SystemExit("mime_prepare FAIL")
    print("mime", "PASS", "image/webp")

    key = "tests/staging/test-dish.webp"
    client = media._client()
    bucket = media._bucket()
    client.put_object(Bucket=bucket, Key=key, Body=prepared, ContentType="image/webp")
    print("upload", "PASS")

    head = client.head_object(Bucket=bucket, Key=key)
    print("exists", "PASS" if head.get("ContentLength") == len(prepared) else "FAIL")
    print("content_type", head.get("ContentType"))

    body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    same = hashlib.sha256(body).digest() == hashlib.sha256(prepared).digest()
    print("read_match", "PASS" if same else "FAIL")

    url = client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=60,
    )
    print("presign", "PASS" if url.startswith("https://") else "FAIL")
    print("presign_expires_seconds", 60)
    print("presign_url", "(hidden)")

    if os.environ.get("CONFIRM_STORAGE_CLEANUP") == "yes":
        client.delete_object(Bucket=bucket, Key=key)
        print("cleanup", "PASS")
    else:
        print("cleanup", "NOT RUN")
        print("reason", "Test object left in tests/. Set CONFIRM_STORAGE_CLEANUP=yes to delete only this test key.")


if __name__ == "__main__":
    main()
