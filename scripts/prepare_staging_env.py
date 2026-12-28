"""Add non-secret staging app settings to .env.staging."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".env.staging"
SETTINGS = {
    "APP_ENV": "staging",
    "PORT": "3001",
    "ADMIN_LOGIN": "test_admin",
    "ADMIN_PASSWORD": "StagingTest#2026",
    "BOT_TOKEN": "",
    "RUN_BOT": "0",
    "WEBAPP_URL": "",
    "CAFE_USE_NEON": "1",
    "CAFE_DB": "",
    "MEDIA_STORAGE": "neon",
    "MEDIA_BUCKET_ACCESS": "private",
    "AWS_S3_BUCKET_NAME": "uploads",
    "FRONTEND_URL": "http://127.0.0.1:3001",
    "CORS_ALLOWED_ORIGINS": "http://127.0.0.1:3001",
}


def upsert(lines, key, value):
    prefix = key + "="
    out = []
    replaced = False
    for line in lines:
        if line.startswith(prefix):
            if not replaced:
                out.append(prefix + value)
                replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(prefix + value)
    return out


def main():
    if not TARGET.exists():
        raise SystemExit(".env.staging is missing")
    lines = TARGET.read_text(encoding="utf-8").splitlines()
    for key, value in SETTINGS.items():
        lines = upsert(lines, key, value)
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("staging_env_prepared", "yes")
    print("APP_ENV", "staging")
    print("PORT", "3001")
    print("MEDIA_STORAGE", "neon")
    print("bucket", "uploads")


if __name__ == "__main__":
    main()
