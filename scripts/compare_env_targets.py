"""Compare production and staging env targets without printing secrets."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def digest(value):
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()[:12]


def main():
    prod = load(ROOT / ".env")
    staging = load(ROOT / ".env.staging")
    keys = [
        "DATABASE_URL",
        "DATABASE_URL_UNPOOLED",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_ENDPOINT_URL_S3",
        "NEON_BRANCH",
        "NEON_BRANCH_ID",
    ]
    for key in keys:
        same = (prod.get(key) or "") == (staging.get(key) or "")
        print(key, "same" if same else "different", "prod", digest(prod.get(key)), "staging", digest(staging.get(key)))
    print("prod_branch", prod.get("NEON_BRANCH"))
    print("staging_branch", staging.get("NEON_BRANCH"))
    print("prod_branch_id", prod.get("NEON_BRANCH_ID"))
    print("staging_branch_id", staging.get("NEON_BRANCH_ID"))


if __name__ == "__main__":
    main()
