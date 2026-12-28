"""Confirm waiter work endpoint on staging after login. Prints no tokens."""

import json
import os
import sys
from pathlib import Path
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from neon_guard import load_env, require_staging


def call(method, path, body=None, token=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request("http://127.0.0.1:3001" + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8") or "{}")


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("work")
    status, options = call("GET", "/api/staff/options")
    waiters = [row for row in options if row.get("role") == "waiter"]
    if status != 200 or not waiters:
        raise SystemExit(("waiters", status, options))
    status, login = call("POST", "/api/login/staff", {"staff_id": waiters[0]["id"], "language": "tg"})
    if status != 200:
        raise SystemExit(("login", status))
    status, work = call("GET", "/api/work", token=login["token"])
    if status != 200 or "tables" not in work:
        raise SystemExit(("work", status, work))
    print("waiter_work", "PASS", "tables", len(work.get("tables") or []))
    call("POST", "/api/logout", {}, login["token"])
    print("OK")


if __name__ == "__main__":
    main()
