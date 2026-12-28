"""Extra staging security checks that do not print tokens."""

import base64
import json
import os
import sys
from io import BytesIO
from pathlib import Path
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging

BASE = "http://127.0.0.1:3001"


def call(method, path, body=None, token=None, raw=False):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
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


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("security")
    status, login, _ = call("POST", "/api/login/admin", {
        "login": os.environ.get("ADMIN_LOGIN") or "test_admin",
        "password": os.environ.get("ADMIN_PASSWORD") or "",
        "language": "tg",
    })
    if status != 200:
        raise SystemExit(("admin login", status))
    admin = login["token"]

    status, staff, _ = call("POST", "/api/admin/staff", {
        "name": "TEST Security Пешхизмат",
        "role": "waiter",
        "salary": 0,
    }, admin)
    if status != 200:
        raise SystemExit(("staff", status, staff))
    waiter_id = staff["id"]
    status, waiter_login, _ = call("POST", "/api/login/staff", {"staff_id": waiter_id, "language": "tg"})
    waiter = waiter_login["token"]

    status, role_change, _ = call("PATCH", f"/api/admin/staff/{waiter_id}", {
        "name": "TEST Security Пешхизмат",
        "role": "cashier",
        "salary": 0,
        "active": True,
    }, waiter)
    if status != 403:
        raise SystemExit(("self role change", status, role_change))
    print("self_role_change", "PASS")

    status, staff_admin, _ = call("GET", "/api/admin/staff", token=waiter)
    if status != 403:
        raise SystemExit(("staff admin list", status))
    print("staff_admin_denied", "PASS")

    from PIL import Image

    image = Image.new("RGB", (16, 16), (10, 20, 30))
    out = BytesIO()
    image.save(out, format="JPEG", quality=80)
    damaged = out.getvalue()[:40]
    status, bad, _ = call("POST", "/api/admin/dishes", {
        "name_tg": "TEST damaged",
        "section_tg": "TEST Меню",
        "price": 10,
        "photo": "data:image/jpeg;base64," + base64.b64encode(damaged).decode(),
    }, admin)
    if status != 400:
        raise SystemExit(("damaged file", status, bad))
    print("damaged_file", "PASS")

    status, denied, headers = call("GET", "/api/admin/overview", raw=True)
    if status != 401:
        raise SystemExit(("unauth overview", status))
    text = denied.decode("utf-8", "replace") if isinstance(denied, (bytes, bytearray)) else str(denied)
    if "Traceback" in text or "psycopg" in text:
        raise SystemExit("traceback leaked")
    print("error_no_traceback", "PASS")

    status, cafe, _ = call("GET", "/config.js", raw=True)
    body = cafe.decode("utf-8")
    if "AWS_" in body or "SECRET" in body or "postgres" in body.lower():
        raise SystemExit("secret in config")
    print("config_public", "PASS", body.strip())
    print("OK")


if __name__ == "__main__":
    main()
