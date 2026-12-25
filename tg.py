"""Telegram Bot API and Mini App initData check."""

import hashlib
import hmac
import json
import os
import time
import urllib.request
from urllib.parse import parse_qsl


def bot_token():
    return os.environ.get("BOT_TOKEN", "").strip()


def api(method, payload, token=None):
    token = token or bot_token()
    if not token:
        return None
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_message(chat_id, text, reply_markup=None):
    if not bot_token() or not chat_id or not text:
        return None
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return api("sendMessage", payload)


def verify_init_data(init_data, max_age=86400):
    token = bot_token()
    if not init_data or not token:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received = pairs.pop("hash", None)
    if not received:
        return None
    check = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode("utf-8"), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(digest, received):
        return None
    try:
        auth_date = int(pairs.get("auth_date") or "0")
    except ValueError:
        return None
    if time.time() - auth_date > max_age:
        return None
    try:
        user = json.loads(pairs.get("user") or "{}")
    except json.JSONDecodeError:
        return None
    if "id" not in user:
        return None
    return user
