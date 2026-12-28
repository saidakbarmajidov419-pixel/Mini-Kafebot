"""Dish photo storage: local files in development, Neon Object Storage in production."""

import os
import secrets
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEY_PREFIX = "products"


def dish_dir():
    custom = (os.environ.get("MEDIA_DIR") or "").strip()
    return Path(custom) if custom else ROOT / "public" / "img" / "dishes"


def storage_mode():
    mode = (os.environ.get("MEDIA_STORAGE") or "").strip().lower()
    if mode in ("local", "neon"):
        return mode
    if (os.environ.get("APP_ENV") or "").strip().lower() in ("production", "staging"):
        return "neon"
    return "local"


def photo_max_bytes():
    try:
        return max(32_000, int(os.environ.get("PHOTO_MAX_BYTES") or 5_242_880))
    except ValueError:
        return 5_242_880


def photo_max_side():
    try:
        return max(320, int(os.environ.get("PHOTO_MAX_SIDE") or 1280))
    except ValueError:
        return 1280


def photo_webp_quality():
    try:
        return min(95, max(60, int(os.environ.get("PHOTO_WEBP_QUALITY") or 82)))
    except ValueError:
        return 82


def make_thumb():
    return (os.environ.get("PHOTO_MAKE_THUMB") or "true").strip().lower() != "false"


def thumb_side():
    try:
        return max(64, int(os.environ.get("PHOTO_THUMB_SIDE") or 160))
    except ValueError:
        return 160


def bucket_access():
    value = (os.environ.get("MEDIA_BUCKET_ACCESS") or "private").strip().lower()
    return "public_read" if value == "public_read" else "private"


def neon_configured():
    return all(
        (os.environ.get(name) or "").strip()
        for name in (
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
            "AWS_ENDPOINT_URL_S3",
            "AWS_REGION",
            "AWS_S3_BUCKET_NAME",
        )
    )


def _client():
    if not neon_configured():
        raise RuntimeError("neon_storage_unconfigured")
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"].strip(),
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"].strip(),
        region_name=os.environ["AWS_REGION"].strip(),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            retries={"max_attempts": 5, "mode": "standard"},
        ),
    )


def _bucket():
    return os.environ["AWS_S3_BUCKET_NAME"].strip()


def public_url(object_key):
    endpoint = os.environ["AWS_ENDPOINT_URL_S3"].strip().rstrip("/")
    return f"{endpoint}/{_bucket()}/{object_key}"


def prepare_image(raw):
    from PIL import Image, ImageOps, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 20_000_000
    try:
        with Image.open(BytesIO(raw)) as probe:
            if probe.format not in ("JPEG", "PNG", "WEBP"):
                raise ValueError("photo_invalid")
            probe.verify()
        image = Image.open(BytesIO(raw))
        image.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValueError("photo_invalid") from exc
    except Exception as exc:
        raise ValueError("photo_invalid") from exc
    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif image.mode == "L":
        image = image.convert("RGB")
    image.thumbnail((photo_max_side(), photo_max_side()))
    out = BytesIO()
    image.save(out, format="WEBP", quality=photo_webp_quality(), method=4)
    data = out.getvalue()
    thumb = b""
    if make_thumb():
        small = image.copy()
        small.thumbnail((thumb_side(), thumb_side()))
        thumb_out = BytesIO()
        small.save(thumb_out, format="WEBP", quality=photo_webp_quality(), method=4)
        thumb = thumb_out.getvalue()
    return data, thumb


def save_local(dish_id, raw, thumb=b""):
    folder = dish_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{int(dish_id)}.webp"
    for old in folder.glob(f"{int(dish_id)}.*"):
        if old != path:
            old.unlink()
    path.write_bytes(raw)
    if thumb:
        (folder / f"{int(dish_id)}.thumb.webp").write_bytes(thumb)
    return f"/img/dishes/{int(dish_id)}.webp", ""


def upload_neon(dish_id, raw, thumb=b""):
    client = _client()
    token = secrets.token_hex(8)
    object_key = f"{KEY_PREFIX}/{int(dish_id)}/{token}.webp"
    client.put_object(
        Bucket=_bucket(),
        Key=object_key,
        Body=raw,
        ContentType="image/webp",
        CacheControl="public, max-age=86400",
    )
    if thumb:
        client.put_object(
            Bucket=_bucket(),
            Key=f"{KEY_PREFIX}/{int(dish_id)}/{token}-thumb.webp",
            Body=thumb,
            ContentType="image/webp",
            CacheControl="public, max-age=86400",
        )
    if bucket_access() == "private":
        return f"/api/media/{object_key}", object_key
    url = public_url(object_key)
    if not url.startswith("https://"):
        raise RuntimeError("neon_storage_url")
    return url, object_key


def store_bytes(dish_id, raw, ext=""):
    prepared, thumb = prepare_image(raw)
    if storage_mode() == "neon":
        return upload_neon(dish_id, prepared, thumb)
    return save_local(dish_id, prepared, thumb)


def _safe_key(object_key):
    key = (object_key or "").strip().lstrip("/")
    parts = key.split("/")
    if len(parts) != 3 or parts[0] != KEY_PREFIX:
        return ""
    if not parts[1].isdigit():
        return ""
    name = parts[2]
    if not name.endswith(".webp") or ".." in key:
        return ""
    return key


def presign_get(object_key, expires=300):
    key = _safe_key(object_key)
    if not key:
        raise FileNotFoundError(object_key)
    client = _client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": _bucket(), "Key": key},
        ExpiresIn=max(30, min(int(expires), 900)),
    )


def read_object(object_key):
    key = _safe_key(object_key)
    if not key:
        raise FileNotFoundError(object_key)
    if storage_mode() != "neon":
        raise FileNotFoundError(object_key)
    client = _client()
    response = client.get_object(Bucket=_bucket(), Key=key)
    return response["Body"].read(), response.get("ContentType") or "image/webp"


def delete_stored(object_key, photo_url=""):
    object_key = _safe_key(object_key)
    photo_url = (photo_url or "").strip()
    if object_key and storage_mode() == "neon" and neon_configured():
        try:
            client = _client()
            keys = [object_key]
            if object_key.endswith(".webp") and not object_key.endswith("-thumb.webp"):
                keys.append(object_key[:-5] + "-thumb.webp")
            for key in keys:
                client.delete_object(Bucket=_bucket(), Key=key)
        except Exception as exc:
            print("Neon storage delete failed:", type(exc).__name__)
        return
    if photo_url.startswith("/img/dishes/"):
        name = photo_url.rsplit("/", 1)[-1]
        folder = dish_dir()
        path = folder / name
        if path.is_file() and path.resolve().parent == folder.resolve():
            path.unlink()
        thumb = folder / (path.stem + ".thumb.webp")
        if thumb.is_file() and thumb.resolve().parent == folder.resolve():
            thumb.unlink()
