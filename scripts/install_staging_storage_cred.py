"""Write a staging-only storage credential into .env.staging. Never prints secrets."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "staging-cred.json"
TARGET = ROOT / ".env.staging"


def upsert(lines, key, value):
    prefix = key + "="
    replaced = False
    out = []
    for line in lines:
        if line.startswith(prefix):
            out.append(prefix + value)
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(prefix + value)
    return out


def main():
    if not SOURCE.is_file():
        raise SystemExit("staging credential file is missing")
    payload = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    token_id = (payload.get("token_id") or "").strip()
    secret = (payload.get("s3_secret_access_key") or "").strip()
    branch_id = (payload.get("branch_id") or "").strip()
    if not token_id or not secret:
        raise SystemExit("staging credential payload is incomplete")
    if branch_id and branch_id != "br-wispy-field-bh8t0ack":
        raise SystemExit("credential is not bound to the staging branch")
    lines = TARGET.read_text(encoding="utf-8").splitlines() if TARGET.exists() else []
    lines = upsert(lines, "AWS_ACCESS_KEY_ID", token_id)
    lines = upsert(lines, "AWS_SECRET_ACCESS_KEY", secret)
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    SOURCE.unlink()
    print("staging_storage_credential", "installed")
    print("staging_credential_branch", branch_id or "(unknown)")
    print("staging_token_short", payload.get("token_id_short") or "(hidden)")


if __name__ == "__main__":
    sys.exit(main())
