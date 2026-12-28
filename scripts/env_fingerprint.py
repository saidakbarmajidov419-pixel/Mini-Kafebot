"""Print non-secret env fingerprints for branch safety checks."""

import hashlib
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def host_tail(url):
    parsed = urlparse(url if "://" in url else "https://" + url)
    host = parsed.hostname or ""
    return host[-42:] if host else "(none)"


def digest(value):
    if not value:
        return "(empty)"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def report(label, path):
    values = load(path)
    print("file", label, "exists", path.exists())
    print("APP_ENV", values.get("APP_ENV") or "(missing)")
    print("NEON_BRANCH", values.get("NEON_BRANCH") or "(missing)")
    print("NEON_BRANCH_ID", values.get("NEON_BRANCH_ID") or "(missing)")
    print("db_host_tail", host_tail(values.get("DATABASE_URL") or ""))
    print("storage_host_tail", host_tail(values.get("AWS_ENDPOINT_URL_S3") or ""))
    print("bucket", values.get("AWS_S3_BUCKET_NAME") or "(missing)")
    print("region", values.get("AWS_REGION") or "(missing)")
    print("db_fingerprint", digest(values.get("DATABASE_URL") or ""))
    print("storage_endpoint_fingerprint", digest(values.get("AWS_ENDPOINT_URL_S3") or ""))
    print("access_key_fingerprint", digest(values.get("AWS_ACCESS_KEY_ID") or ""))


def main():
    report("env", ROOT / ".env")
    report("staging", ROOT / ".env.staging")


if __name__ == "__main__":
    main()
