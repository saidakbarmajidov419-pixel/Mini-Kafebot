"""Refuse writes unless the target Neon branch is identified and allowed."""

import os
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]


def load_env(path, override=False):
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if override or key not in os.environ:
            os.environ[key] = value


def host_of(url):
    text = (url or "").strip()
    if not text:
        return ""
    parsed = urlparse(text if "://" in text else "postgresql://" + text)
    return (parsed.hostname or "").lower()


def production_hosts():
    hosts = set()
    env_path = ROOT / ".env"
    if not env_path.exists():
        return hosts
    values = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    for key in ("DATABASE_URL", "DATABASE_URL_UNPOOLED", "AWS_ENDPOINT_URL_S3"):
        host = host_of(values.get(key) or "")
        if host:
            hosts.add(host)
    return hosts


def branch_name():
    return (os.environ.get("NEON_BRANCH") or "").strip().lower()


def require_identified_branch():
    name = branch_name()
    branch_id = (os.environ.get("NEON_BRANCH_ID") or "").strip()
    if not name or not branch_id:
        raise SystemExit("Cannot identify Neon branch. Set NEON_BRANCH and NEON_BRANCH_ID.")
    return name, branch_id


def require_staging(kind="write"):
    name, branch_id = require_identified_branch()
    db_host = host_of(os.environ.get("DATABASE_URL") or "")
    storage_host = host_of(os.environ.get("AWS_ENDPOINT_URL_S3") or "")
    prod_hosts = production_hosts()
    if name != "staging":
        raise SystemExit(f"{kind} refused: target branch is {name or '(unknown)'}, not staging.")
    if db_host and db_host in prod_hosts:
        raise SystemExit(f"{kind} refused: DATABASE_URL points at the production host.")
    if storage_host and storage_host in prod_hosts:
        raise SystemExit(f"{kind} refused: storage endpoint points at production.")
    print("target_branch", name)
    print("target_branch_id", branch_id)
    print("target_db_host_tail", db_host[-42:] if db_host else "(none)")
    if storage_host:
        print("target_storage_host_tail", storage_host[-42:])
    return name, branch_id


def require_not_production_unless_confirmed(confirm_name):
    name, _branch_id = require_identified_branch()
    if name == "production" and os.environ.get(confirm_name) != "yes":
        raise SystemExit(f"Production {confirm_name} is required before writing to production.")
    if name not in ("staging", "production"):
        raise SystemExit(f"Refusing to write to unexpected branch {name}.")
    return name
