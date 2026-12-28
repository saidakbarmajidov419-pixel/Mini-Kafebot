"""Safe Neon checks. Prints only status, never secrets or connection strings."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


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


def main():
    load_env(ROOT / ".env")
    print("DATABASE_URL_set", present("DATABASE_URL"))
    print("DATABASE_URL_UNPOOLED_set", present("DATABASE_URL_UNPOOLED"))
    print("AWS_ACCESS_KEY_ID_set", present("AWS_ACCESS_KEY_ID"))
    print("AWS_SECRET_ACCESS_KEY_set", present("AWS_SECRET_ACCESS_KEY"))
    print("AWS_ENDPOINT_URL_S3_set", present("AWS_ENDPOINT_URL_S3"))
    print("AWS_REGION_set", present("AWS_REGION"))
    print("AWS_S3_BUCKET_NAME_set", present("AWS_S3_BUCKET_NAME"))

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url.startswith(("postgres://", "postgresql://")):
        print("postgres_select_1", "NOT RUN")
        return
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"

    import psycopg

    with psycopg.connect(url, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            one = cur.fetchone()[0]
            cur.execute("SELECT current_database(), version()")
            dbname, version = cur.fetchone()
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
                """
            )
            tables = [row[0] for row in cur.fetchall()]
    print("postgres_select_1", one)
    print("postgres_database", dbname)
    print("postgres_version_major", version.split()[1] if version else "")
    print("postgres_tables", ",".join(tables) if tables else "(none)")

    if present("AWS_ACCESS_KEY_ID") == "yes" and present("AWS_ENDPOINT_URL_S3") == "yes":
        import boto3
        from botocore.config import Config

        client = boto3.client(
            "s3",
            endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"].strip(),
            aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"].strip(),
            aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"].strip(),
            region_name=os.environ["AWS_REGION"].strip(),
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        try:
            buckets = [item["Name"] for item in client.list_buckets().get("Buckets", [])]
            print("storage_list_buckets", ",".join(buckets) if buckets else "(none)")
        except Exception as exc:
            code = ""
            response = getattr(exc, "response", None) or {}
            code = ((response.get("Error") or {}).get("Code") or type(exc).__name__)
            print("storage_list_buckets", "FAIL", code)
    else:
        print("storage_list_buckets", "NOT RUN")


if __name__ == "__main__":
    main()
