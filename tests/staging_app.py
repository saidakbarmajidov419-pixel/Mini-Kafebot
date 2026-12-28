"""HTTP checks against the local staging backend. Uses only TEST data."""

import base64
import json
import os
import sys
import time
from io import BytesIO
from pathlib import Path
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging

BASE = "http://127.0.0.1:3001"


def call(method, path, body=None, token=None, origin=None, raw=False):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if origin:
        req.add_header("Origin", origin)
    try:
        with request.urlopen(req, timeout=20) as resp:
            payload = resp.read()
            if raw:
                return resp.status, payload, dict(resp.headers)
            text = payload.decode("utf-8")
            return resp.status, json.loads(text) if text else {}, dict(resp.headers)
    except error.HTTPError as exc:
        payload = exc.read()
        if raw:
            return exc.code, payload, dict(exc.headers)
        text = payload.decode("utf-8")
        try:
            parsed = json.loads(text) if text else {}
        except json.JSONDecodeError:
            parsed = {"raw": text[:80]}
        return exc.code, parsed, dict(exc.headers)


def jpeg_bytes(color=(180, 40, 40)):
    from PIL import Image

    image = Image.new("RGB", (40, 24), color)
    out = BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def data_url(raw, mime="image/jpeg"):
    return "data:" + mime + ";base64," + base64.b64encode(raw).decode()


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("app")
    status, body, _ = call("GET", "/health")
    if status != 200 or body.get("status") != "ok":
        raise SystemExit(("health", status, body))
    print("health", "PASS")
    status, body, _ = call("GET", "/ready")
    if status != 200 or body.get("status") != "ok":
        raise SystemExit(("ready", status, body))
    print("ready", "PASS")

    status, denied, _ = call("GET", "/api/admin/dishes")
    if status != 401:
        raise SystemExit(("admin unauth", status, denied))
    print("admin_auth_required", "PASS")

    status, login, _ = call("POST", "/api/login/admin", {
        "login": os.environ.get("ADMIN_LOGIN") or "test_admin",
        "password": os.environ.get("ADMIN_PASSWORD") or "",
        "language": "tg",
    })
    if status != 200 or not login.get("token"):
        raise SystemExit(("admin login", status, login.get("error")))
    admin = login["token"]
    print("admin_login", "PASS")

    status, dishes, _ = call("GET", "/api/admin/dishes", token=admin)
    if status != 200 or not isinstance(dishes, list):
        raise SystemExit(("list dishes", status))
    print("list_dishes", "PASS", "count", len(dishes))

    mark = "TEST API " + str(int(time.time()))
    status, dish, _ = call("POST", "/api/admin/dishes", {
        "name_tg": mark + " Шӯрбо",
        "name_ru": mark + " суп",
        "name_en": mark + " soup",
        "section_tg": "TEST Меню",
        "price": 12,
        "photo": data_url(jpeg_bytes()),
    }, admin)
    if status != 200 or not str(dish.get("photo") or "").startswith("/api/media/products/"):
        raise SystemExit(("create dish photo", status, dish))
    dish_id = dish["id"]
    photo_path = dish["photo"]
    print("create_dish", "PASS", dish_id)

    status, media, headers = call("GET", photo_path, raw=True)
    if status != 200 or headers.get("Content-Type") != "image/webp" or media[:4] != b"RIFF":
        raise SystemExit(("media get", status, headers.get("Content-Type")))
    print("api_media", "PASS")

    status, updated, _ = call("PATCH", "/api/admin/dishes/" + str(dish_id), {
        "name_tg": mark + " Шӯрбо 2",
        "section_tg": "TEST Меню",
        "price": 13,
        "photo": data_url(jpeg_bytes((40, 90, 160))),
    }, admin)
    if status != 200 or updated.get("photo") == photo_path:
        raise SystemExit(("replace photo", status, updated.get("photo")))
    print("replace_photo", "PASS")

    status, cleared, _ = call("PATCH", "/api/admin/dishes/" + str(dish_id), {
        "name_tg": mark + " Шӯрбо 2",
        "section_tg": "TEST Меню",
        "price": 13,
        "photo": "",
    }, admin)
    if status != 200 or cleared.get("photo"):
        raise SystemExit(("delete photo", status, cleared.get("photo")))
    print("delete_photo", "PASS")

    status, missing, _ = call("GET", photo_path, raw=True)
    if status != 404:
        raise SystemExit(("old media should 404", status))
    print("missing_photo", "PASS")

    status, trav, _ = call("GET", "/api/media/../server.py", raw=True)
    if status != 404:
        raise SystemExit(("path traversal", status))
    status, badext, _ = call("GET", "/api/media/products/1/not-a-photo.jpg", raw=True)
    if status != 404:
        raise SystemExit(("bad extension", status))
    status, arbitrary, _ = call("GET", "/api/media/tests/staging/test-dish.webp", raw=True)
    if status != 404:
        raise SystemExit(("arbitrary private object", status))
    print("media_guards", "PASS")

    status, bad_mime, _ = call("POST", "/api/admin/dishes", {
        "name_tg": mark + " bad mime",
        "section_tg": "TEST Меню",
        "price": 10,
        "photo": data_url(b"not-an-image-bytes-here-and-more-padding", "image/jpeg"),
    }, admin)
    if status != 400:
        raise SystemExit(("bad mime", status, bad_mime))
    huge = b"\xff\xd8\xff" + b"a" * 5_242_880
    status, big, _ = call("POST", "/api/admin/dishes", {
        "name_tg": mark + " big",
        "section_tg": "TEST Меню",
        "price": 10,
        "photo": data_url(huge),
    }, admin)
    if status != 400:
        raise SystemExit(("too big", status, big))
    print("photo_validation", "PASS")

    status, staff, _ = call("POST", "/api/admin/staff", {
        "name": mark + " Пешхизмат",
        "role": "waiter",
        "salary": 0,
    }, admin)
    if status != 200:
        raise SystemExit(("staff waiter", status, staff))
    waiter_id = staff["id"]
    status, cook, _ = call("POST", "/api/admin/staff", {
        "name": mark + " Ошпаз",
        "role": "cook",
        "salary": 0,
    }, admin)
    if status != 200:
        raise SystemExit(("staff cook", status, cook))
    status, cashier, _ = call("POST", "/api/admin/staff", {
        "name": mark + " Касир",
        "role": "cashier",
        "salary": 0,
    }, admin)
    if status != 200:
        raise SystemExit(("staff cashier", status, cashier))
    status, table, _ = call("POST", "/api/admin/tables", {"label": mark + " Стол"}, admin)
    if status != 200:
        raise SystemExit(("table", status, table))
    table_id = table["id"]
    print("staff_tables", "PASS")

    status, waiter_login, _ = call("POST", "/api/login/staff", {"staff_id": waiter_id, "language": "tg"})
    waiter = waiter_login["token"]
    status, cook_login, _ = call("POST", "/api/login/staff", {"staff_id": cook["id"], "language": "tg"})
    if status != 200 or (cook_login.get("user") or {}).get("role") != "cook":
        raise SystemExit(("cook login", status, cook_login.get("user")))
    cook_token = cook_login["token"]
    status, cashier_login, _ = call("POST", "/api/login/staff", {"staff_id": cashier["id"], "language": "tg"})
    cashier_token = cashier_login["token"]

    status, forbidden, _ = call("GET", "/api/admin/staff", token=waiter)
    if status != 403:
        raise SystemExit(("waiter admin", status, forbidden))
    status, cashier_admin, _ = call("PUT", "/api/admin/cafe", {
        "name_tg": "TEST Cafe",
        "name_ru": "TEST Cafe",
        "name_en": "TEST Cafe",
    }, cashier_token)
    if status != 403:
        raise SystemExit(("cashier settings", status, cashier_admin))
    print("roles", "PASS")

    status, taken, _ = call("POST", f"/api/waiter/tables/{table_id}/take", {}, waiter)
    if status != 200:
        raise SystemExit(("take table", status, taken))
    status, order, _ = call("POST", "/api/waiter/orders", {
        "table_id": table_id,
        "items": [{"dish_id": dish_id, "qty": 1}],
        "note": "TEST order",
    }, waiter)
    if status != 200:
        raise SystemExit(("create order", status, order))
    order_id = (order.get("order") or {}).get("id") or order.get("id")
    if not order_id:
        raise SystemExit(("order id missing", order))
    print("order_created", order_id)
    status, taken_cook, _ = call("POST", f"/api/cook/orders/{order_id}/take", {}, cook_token)
    if status != 200:
        raise SystemExit(("cook take", status, taken_cook, order_id))
    status, ready, _ = call("POST", f"/api/cook/orders/{order_id}/ready", {}, cook_token)
    if status != 200:
        raise SystemExit(("cook ready", status, ready))
    print("order_flow", "PASS", order_id)

    status, served, _ = call("POST", f"/api/waiter/orders/{order_id}/served", {}, waiter)
    if status != 200:
        raise SystemExit(("served", status, served))
    status, bill, _ = call("POST", f"/api/waiter/tables/{table_id}/bill", {}, waiter)
    if status != 200:
        raise SystemExit(("bill", status, bill))
    status, receipt, _ = call("POST", f"/api/cashier/tables/{table_id}/receipt", {"language": "tg"}, cashier_token)
    if status != 200:
        raise SystemExit(("receipt", status, receipt))
    print("receipt", "PASS")
    status, expense, _ = call("POST", "/api/cashier/expenses", {"title": mark + " расход", "amount": 1}, cashier_token)
    if status != 200:
        raise SystemExit(("expense", status, expense))
    print("expense", "PASS")

    status, cors_ok, headers = call("GET", "/api/cafe", origin="http://127.0.0.1:3001")
    if headers.get("Access-Control-Allow-Origin") != "http://127.0.0.1:3001":
        raise SystemExit(("cors allow", headers.get("Access-Control-Allow-Origin")))
    status, cors_bad, headers = call("GET", "/api/cafe", origin="https://evil.example")
    if headers.get("Access-Control-Allow-Origin"):
        raise SystemExit(("cors leak", headers.get("Access-Control-Allow-Origin")))
    req = request.Request(BASE + "/api/cafe", method="OPTIONS")
    req.add_header("Origin", "http://127.0.0.1:3001")
    with request.urlopen(req, timeout=10) as resp:
        if resp.status != 204:
            raise SystemExit(("options", resp.status))
    print("cors_options", "PASS")

    status, inj, _ = call("POST", "/api/login/admin", {
        "login": "test_admin' OR '1'='1",
        "password": "x",
        "language": "tg",
    })
    if status != 401:
        raise SystemExit(("sql injection login", status, inj))
    print("sql_injection", "PASS")

    status, idor, _ = call("POST", f"/api/waiter/orders/{order_id}/cancel", {}, cook_token)
    if status not in (403, 404):
        raise SystemExit(("idor cook cancel", status, idor))
    print("idor", "PASS")
    print("OK")


if __name__ == "__main__":
    main()
