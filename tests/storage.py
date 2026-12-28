"""Local image preparation and mocked Neon Object Storage uploads."""

import os
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["MEDIA_STORAGE"] = "local"
os.environ["APP_ENV"] = "development"
os.environ.pop("DATABASE_URL", None)

from PIL import Image  # noqa: E402
import media  # noqa: E402


def jpeg_bytes():
    image = Image.new("RGB", (40, 20), (180, 40, 40))
    out = BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def main():
    raw = jpeg_bytes()
    prepared, thumb = media.prepare_image(raw)
    if prepared[:4] != b"RIFF" or prepared[8:12] != b"WEBP":
        raise SystemExit("webp conversion failed")
    if not thumb:
        raise SystemExit("thumbnail missing")
    opened = Image.open(BytesIO(prepared))
    if opened.size[0] > media.photo_max_side() or opened.size[1] > media.photo_max_side():
        raise SystemExit(opened.size)

    os.environ["MEDIA_STORAGE"] = "neon"
    os.environ["MEDIA_BUCKET_ACCESS"] = "public_read"
    os.environ["AWS_ACCESS_KEY_ID"] = "test-key"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "test-secret"
    os.environ["AWS_ENDPOINT_URL_S3"] = "https://storage.example.test"
    os.environ["AWS_REGION"] = "us-east-2"
    os.environ["AWS_S3_BUCKET_NAME"] = "cafe-photos"

    client = MagicMock()
    with patch.object(media, "_client", return_value=client):
        url, key = media.upload_neon(7, prepared, thumb)
    if not key.startswith("products/7/") or not key.endswith(".webp"):
        raise SystemExit(key)
    if url != "https://storage.example.test/cafe-photos/" + key:
        raise SystemExit(url)
    if client.put_object.call_count != 2:
        raise SystemExit(client.put_object.call_count)
    put_kwargs = client.put_object.call_args_list[0].kwargs
    if put_kwargs["ContentType"] != "image/webp":
        raise SystemExit(put_kwargs)

    os.environ["MEDIA_BUCKET_ACCESS"] = "private"
    with patch.object(media, "_client", return_value=client):
        private_url, private_key = media.upload_neon(7, prepared, b"")
    if private_url != "/api/media/" + private_key:
        raise SystemExit(private_url)

    frontend = (ROOT / "public" / "app.js").read_text(encoding="utf-8")
    if "AWS_SECRET_ACCESS_KEY" in frontend or "test-secret" in frontend:
        raise SystemExit("secret in frontend")
    print("OK")


if __name__ == "__main__":
    main()
