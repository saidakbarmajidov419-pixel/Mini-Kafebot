"""Confirm a bad storage endpoint fails without printing secrets."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env, require_staging


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("storage-unavailable")
    os.environ["AWS_ENDPOINT_URL_S3"] = "https://127.0.0.1:1"
    import media

    try:
        media._client().head_bucket(Bucket=media._bucket())
        print("storage_unavailable", "FAIL")
    except Exception as exc:
        print("storage_unavailable", "PASS", type(exc).__name__)


if __name__ == "__main__":
    main()
