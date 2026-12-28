"""Debug staging cook login without printing tokens."""

import json
import os
import sys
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
    require_staging("debug")
    login = call("POST", "/api/login/admin", {
        "login": os.environ["ADMIN_LOGIN"],
        "password": os.environ["ADMIN_PASSWORD"],
        "language": "tg",
    })
    staff = call("GET", "/api/admin/staff", token=login["token"])
    for row in staff:
        if str(row.get("name") or "").startswith("TEST API"):
            print("staff", row["id"], row["role"], row["name"])
            session = call("POST", "/api/login/staff", {"staff_id": row["id"], "language": "tg"})
            me = call("GET", "/api/me", token=session["token"])
            print("me_role", me.get("role"), "kind", me.get("kind"))


if __name__ == "__main__":
    main()
