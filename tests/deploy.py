"""Checks prepared for split hosting. Uses a temporary SQLite database."""

import base64
import json
import os
import pathlib
import sys
import tempfile
import threading
from urllib import error, request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["CAFE_DB"] = str(pathlib.Path(tempfile.mkdtemp()) / "cafe.db")
os.environ["ADMIN_LOGIN"] = "admin"
os.environ["ADMIN_PASSWORD"] = "secret12"
os.environ["BOT_TOKEN"] = ""
os.environ["APP_ENV"] = "development"
os.environ["MEDIA_STORAGE"] = "local"
os.environ["MEDIA_DIR"] = str(pathlib.Path(tempfile.mkdtemp()) / "dishes")
os.environ["CORS_ALLOWED_ORIGINS"] = "https://cafe.example"
os.environ.pop("DATABASE_URL", None)

import server  # noqa: E402
import store  # noqa: E402

server.prepare()
httpd = server.make_server("127.0.0.1", 0)
PORT = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"

def make_jpeg():
    from io import BytesIO
    from PIL import Image

    image = Image.new("RGB", (32, 24), (160, 50, 40))
    out = BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


JPEG = make_jpeg()


def call(method, path, body=None, token=None, origin=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if origin:
        req.add_header("Origin", origin)
    try:
        with request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}, dict(resp.headers)
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        payload = json.loads(raw) if raw else {}
        return exc.code, payload, dict(exc.headers)


def main():
    status, body, _ = call("GET", "/health")
    if status != 200 or body.get("status") != "ok":
        raise SystemExit(("health", status, body))
    status, body, _ = call("GET", "/api/health")
    if status != 200 or body.get("ok") is not True:
        raise SystemExit(("api health", status, body))

    status, body, headers = call("GET", "/api/cafe", origin="https://cafe.example")
    if status != 200 or headers.get("Access-Control-Allow-Origin") != "https://cafe.example":
        raise SystemExit(("cors", status, headers.get("Access-Control-Allow-Origin")))
    status, body, headers = call("GET", "/api/cafe", origin="https://evil.example")
    if headers.get("Access-Control-Allow-Origin"):
        raise SystemExit(("cors leak", headers.get("Access-Control-Allow-Origin")))

    status, login, _ = call("POST", "/api/login/admin", {
        "login": "admin", "password": "secret12", "language": "tg",
    })
    if status != 200:
        raise SystemExit(login)
    token = login["token"]

    status, denied, _ = call("POST", "/api/admin/dishes", {
        "name_tg": "Ош", "section_tg": "Хӯрок", "price": 10, "photo": "data:image/jpeg;base64," + base64.b64encode(JPEG).decode(),
    })
    if status != 401:
        raise SystemExit(("photo auth", status, denied))

    status, bad, _ = call("POST", "/api/admin/dishes", {
        "name_tg": "Ош", "section_tg": "Хӯрок", "price": 10,
        "photo": "data:image/jpeg;base64," + base64.b64encode(b"not-an-image-bytes-here-and-more-padding").decode(),
    }, token)
    if status != 400 or bad.get("error") != "photo_invalid":
        raise SystemExit(("bad photo", status, bad))

    huge = b"\xff\xd8\xff" + b"a" * 5_242_880
    status, big, _ = call("POST", "/api/admin/dishes", {
        "name_tg": "Ош", "section_tg": "Хӯрок", "price": 10,
        "photo": "data:image/jpeg;base64," + base64.b64encode(huge).decode(),
    }, token)
    if status != 400 or big.get("error") != "photo_big":
        raise SystemExit(("big photo", status, big))

    status, dish, _ = call("POST", "/api/admin/dishes", {
        "name_tg": "Ош", "section_tg": "Хӯрок", "price": 10,
        "photo": "data:image/jpeg;base64," + base64.b64encode(JPEG).decode(),
    }, token)
    if status != 200 or not str(dish.get("photo") or "").startswith("/img/dishes/"):
        raise SystemExit(("saved photo", status, dish))

    adapted, ignore = store.adapt_sql("INSERT OR IGNORE INTO counters(name, value) VALUES (?, ?)")
    if not ignore or "ON CONFLICT DO NOTHING" not in adapted or "%s" not in adapted:
        raise SystemExit(adapted)

    frontend = (ROOT / "public" / "app.js").read_text(encoding="utf-8")
    config = (ROOT / "public" / "config.js").read_text(encoding="utf-8")
    if "CLOUDINARY_API_SECRET" in frontend or "CLOUDINARY_API_SECRET" in config:
        raise SystemExit("secret leaked to frontend")
    if "AWS_SECRET_ACCESS_KEY" in frontend or "AWS_SECRET_ACCESS_KEY" in config:
        raise SystemExit("storage secret leaked to frontend")
    if "cloudinary" in frontend.lower():
        raise SystemExit("cloudinary remains in frontend")
    if "http://localhost:8000" in frontend or "http://127.0.0.1:8000" in frontend:
        raise SystemExit("hardcoded api host")
    print("OK")


if __name__ == "__main__":
    main()
