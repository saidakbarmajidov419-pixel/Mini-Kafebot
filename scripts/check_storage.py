"""Safe Neon Object Storage diagnostics. Never prints secrets or signed URLs."""

import datetime
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env as load_env_file
from neon_guard import require_identified_branch


def load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def present(name):
    return "yes" if (os.environ.get(name) or "").strip() else "no"


def error_code(exc):
    response = getattr(exc, "response", None) or {}
    return ((response.get("Error") or {}).get("Code") or type(exc).__name__)


def main():
    env_file = os.environ.get("CAFE_ENV_FILE") or ".env"
    load_env_file(ROOT / env_file, override=True)
    name, branch_id = require_identified_branch()
    print("branch", name)
    print("branch_id", branch_id)
    print("utc_now", datetime.datetime.now(datetime.UTC).isoformat())
    for name in (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_ENDPOINT_URL_S3",
        "AWS_REGION",
        "AWS_S3_BUCKET_NAME",
        "MEDIA_STORAGE",
        "MEDIA_BUCKET_ACCESS",
    ):
        print(name + "_set", present(name))

    endpoint = (os.environ.get("AWS_ENDPOINT_URL_S3") or "").strip()
    parsed = urlparse(endpoint)
    print("endpoint_scheme", parsed.scheme or "(none)")
    host = parsed.hostname or ""
    print("endpoint_host_tail", host[-36:] if host else "(none)")
    print("region", (os.environ.get("AWS_REGION") or "").strip() or "(missing)")
    print("bucket", (os.environ.get("AWS_S3_BUCKET_NAME") or "").strip() or "(missing)")
    print("bucket_access", (os.environ.get("MEDIA_BUCKET_ACCESS") or "private").strip())

    try:
        import boto3
        import botocore

        print("boto3", boto3.__version__)
        print("botocore", botocore.__version__)
    except Exception as exc:
        print("boto3_import", "FAIL", type(exc).__name__)
        return

    needed = (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_ENDPOINT_URL_S3",
        "AWS_REGION",
        "AWS_S3_BUCKET_NAME",
    )
    if not all((os.environ.get(name) or "").strip() for name in needed):
        print("storage_connect", "NOT RUN")
        print("recommendation", "Fill the storage variables from Neon Connect, Storage tab.")
        return

    from botocore.config import Config

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"].strip(),
        region_name=os.environ["AWS_REGION"].strip(),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            retries={"max_attempts": 5, "mode": "standard"},
        ),
    )
    try:
        buckets = [item["Name"] for item in client.list_buckets().get("Buckets", [])]
        print("storage_list_buckets", ",".join(buckets) if buckets else "(none)")
        print("storage_connect", "PASS")
    except Exception as exc:
        code = error_code(exc)
        print("storage_list_buckets", "FAIL", code)
        print("storage_connect", "FAIL")
        if code == "RequestTimeTooSkewed":
            print("recommendation", "Check Windows clock and time zone. Do not change the clock until you confirm.")
        elif code in ("InvalidAccessKeyId", "SignatureDoesNotMatch", "AccessDenied"):
            print("recommendation", "Recreate a Neon credential with storage:read and storage:write.")
        else:
            print("recommendation", "Check endpoint, region, path-style addressing, and credential branch.")
        return

    bucket = os.environ["AWS_S3_BUCKET_NAME"].strip()
    try:
        client.head_bucket(Bucket=bucket)
        print("head_bucket", "PASS")
    except Exception as exc:
        print("head_bucket", "FAIL", error_code(exc))
        return
    try:
        listed = client.list_objects_v2(Bucket=bucket, MaxKeys=5)
        print("list_objects", "PASS", "count", listed.get("KeyCount", 0))
    except Exception as exc:
        print("list_objects", "FAIL", error_code(exc))


if __name__ == "__main__":
    main()
