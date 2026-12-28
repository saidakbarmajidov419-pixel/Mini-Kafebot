"""Create one TEST dish with a photo on staging for browser checks. Prints no secrets."""

import base64
import json
import os
import sys
from io import BytesIO
from pathlib import Path
from urllib import request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging


def call(method, path, body=None, token=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request("http://127.0.0.1:3001" + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("browser-dish")
    from PIL import Image

    image = Image.new("RGB", (80, 48), (180, 70, 40))
    out = BytesIO()
    image.save(out, format="JPEG", quality=90)
    photo = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    login = call("POST", "/api/login/admin", {
        "login": os.environ.get("ADMIN_LOGIN") or "test_admin",
        "password": os.environ.get("ADMIN_PASSWORD") or "",
        "language": "tg",
    })
    dish = call("POST", "/api/admin/dishes", {
        "name_tg": "TEST Browser Шӯрбо",
        "name_ru": "TEST Browser суп",
        "name_en": "TEST Browser soup",
        "section_tg": "TEST Меню",
        "price": 15,
        "photo": photo,
    }, login["token"])
    print("dish_id", dish.get("id"))
    print("photo", dish.get("photo"))
    call("POST", "/api/logout", {}, login["token"])
    print("logout", "PASS")


if __name__ == "__main__":
    main()
