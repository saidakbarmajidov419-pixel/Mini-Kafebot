"""Dish photo storage: local files in development, Cloudinary in production."""

import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOLDER = "kafe-saidakbar/dishes"


def dish_dir():
    custom = (os.environ.get("MEDIA_DIR") or "").strip()
    return Path(custom) if custom else ROOT / "public" / "img" / "dishes"


def storage_mode():
    mode = (os.environ.get("MEDIA_STORAGE") or "").strip().lower()
    if mode in ("local", "cloudinary"):
        return mode
    if (os.environ.get("APP_ENV") or "").strip().lower() == "production":
        return "cloudinary"
    return "local"


def cloudinary_configured():
    if (os.environ.get("CLOUDINARY_URL") or "").strip():
        return True
    return all(
        (os.environ.get(name) or "").strip()
        for name in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
    )


def _configure():
    import cloudinary

    url = (os.environ.get("CLOUDINARY_URL") or "").strip()
    if url:
        cloudinary.config(cloudinary_url=url, secure=True)
        return
    cloudinary.config(
        cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip(),
        api_key=os.environ.get("CLOUDINARY_API_KEY", "").strip(),
        api_secret=os.environ.get("CLOUDINARY_API_SECRET", "").strip(),
        secure=True,
    )


def save_local(dish_id, raw, ext):
    folder = dish_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{int(dish_id)}.{ext}"
    for old in folder.glob(f"{int(dish_id)}.*"):
        if old != path:
            old.unlink()
    path.write_bytes(raw)
    return f"/img/dishes/{int(dish_id)}.{ext}", ""


def upload_cloudinary(dish_id, raw, ext):
    if not cloudinary_configured():
        raise RuntimeError("cloudinary_unconfigured")
    import cloudinary.uploader
    from io import BytesIO

    _configure()
    public_id = f"dish-{int(dish_id)}-{secrets.token_hex(8)}"
    result = cloudinary.uploader.upload(
        BytesIO(raw),
        folder=FOLDER,
        public_id=public_id,
        overwrite=False,
        resource_type="image",
        format="jpg" if ext == "jpg" else ext,
        unique_filename=False,
        use_filename=False,
    )
    url = (result.get("secure_url") or "").strip()
    stored_id = (result.get("public_id") or "").strip()
    if not url.startswith("https://") or not stored_id:
        raise RuntimeError("cloudinary_upload")
    return url, stored_id


def store_bytes(dish_id, raw, ext):
    if storage_mode() == "cloudinary":
        return upload_cloudinary(dish_id, raw, ext)
    return save_local(dish_id, raw, ext)


def delete_stored(public_id, photo_url=""):
    public_id = (public_id or "").strip()
    photo_url = (photo_url or "").strip()
    if public_id and storage_mode() == "cloudinary" and cloudinary_configured():
        try:
            import cloudinary.uploader

            _configure()
            cloudinary.uploader.destroy(public_id, resource_type="image", invalidate=True)
        except Exception as exc:
            print("Cloudinary delete failed:", type(exc).__name__)
        return
    if photo_url.startswith("/img/dishes/"):
        name = photo_url.rsplit("/", 1)[-1]
        folder = dish_dir()
        path = folder / name
        if path.is_file() and path.resolve().parent == folder.resolve():
            path.unlink()
