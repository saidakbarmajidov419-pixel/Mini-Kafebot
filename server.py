"""Cafe Mini App server."""

import json
import os
import re
import signal
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import db
import i18n
import tg

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DEFAULT_ENV = """ADMIN_LOGIN=admin
ADMIN_PASSWORD=admin123
PORT=3000
BOT_TOKEN=
WEBAPP_URL=
"""
MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".json": "application/json; charset=utf-8",
}


def load_env(path, override=False):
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


def app_env():
    return (os.environ.get("APP_ENV") or "development").strip().lower()


def production():
    return app_env() == "production"


def staging():
    return app_env() == "staging"


def remote_db():
    return production() or staging()


def should_run_bot():
    if not tg.bot_token():
        return False
    flag = (os.environ.get("RUN_BOT") or "").strip()
    if flag == "0":
        return False
    if flag == "1":
        return True
    return not remote_db()


def prepare():
    env_path = ROOT / (".env.staging" if staging() else ".env")
    if remote_db():
        load_env(env_path, override=staging())
        if staging() and (os.environ.get("NEON_BRANCH") or "").strip().lower() != "staging":
            raise SystemExit("Staging requires NEON_BRANCH=staging")
        if not (os.environ.get("DATABASE_URL") or "").strip():
            raise SystemExit("DATABASE_URL is required for staging and production")
        if os.environ.get("CAFE_DB"):
            raise SystemExit("SQLite fallback is blocked for staging and production")
        mode = (os.environ.get("MEDIA_STORAGE") or "neon").strip().lower()
        if mode == "neon":
            import media
            if not media.neon_configured():
                raise SystemExit("Neon Object Storage variables are required for staging and production")
    else:
        if not env_path.exists():
            env_path.write_text(DEFAULT_ENV, encoding="utf-8")
            print("Created .env — login admin, password admin123. Change it after the first entry.")
        load_env(env_path)
    db.init()


_LOGIN_HITS = {}
_LOGIN_LOCK = threading.Lock()


def login_allowed(ip):
    now = time.time()
    with _LOGIN_LOCK:
        hits = [stamp for stamp in _LOGIN_HITS.get(ip, []) if now - stamp < 60]
        if len(hits) >= 20:
            _LOGIN_HITS[ip] = hits
            return False
        hits.append(now)
        _LOGIN_HITS[ip] = hits
        return True


def allowed_origin(origin):
    origin = (origin or "").strip().rstrip("/")
    allowed = []
    for raw in (os.environ.get("CORS_ALLOWED_ORIGINS") or "").split(","):
        item = raw.strip().rstrip("/")
        if item:
            allowed.append(item)
    frontend = (os.environ.get("FRONTEND_URL") or "").strip().rstrip("/")
    if frontend and frontend not in allowed:
        allowed.append(frontend)
    if origin and origin in allowed:
        return origin
    if not production() and not allowed:
        return origin or "*"
    return ""


def q1(query, key, default=""):
    values = query.get(key) or []
    return values[0] if values else default


def require(user, *roles):
    if not user:
        raise db.ApiError("session", 401)
    if roles and user["role"] not in roles:
        raise db.ApiError("forbidden", 403)
    return user


def dish_fields(body):
    fields = {
        "name_tg": body.get("name_tg") or "",
        "name_ru": body.get("name_ru") or "",
        "name_en": body.get("name_en") or "",
        "section_tg": body.get("section_tg") or "",
        "section_ru": body.get("section_ru") or "",
        "section_en": body.get("section_en") or "",
        "price": body.get("price"),
        "active": body.get("active", True),
    }
    if "photo" in body:
        fields["photo"] = body.get("photo") or ""
    return fields


def dispatch(method, path, query, body, user):
    if method == "GET" and path == "/health":
        return 200, {"status": "ok"}
    if method == "GET" and path in ("/api/health", "/ready"):
        try:
            with db.connect() as conn:
                conn.execute("SELECT 1").fetchone()
        except Exception:
            raise db.ApiError("unavailable", 503)
        if path == "/ready":
            return 200, {"status": "ok"}
        return 200, {"ok": True}
    if method == "GET" and path == "/api/i18n":
        return 200, i18n.bundle(q1(query, "lang", "tg"))
    if method == "GET" and path == "/api/cafe":
        return 200, db.get_cafe()
    if method == "GET" and path == "/api/staff/options":
        return 200, db.staff_options()
    if method == "POST" and path == "/api/login/admin":
        return 200, db.login_admin(body.get("login") or "", body.get("password") or "", body.get("language"))
    if method == "POST" and path == "/api/login/staff":
        return 200, db.login_staff(body.get("staff_id"), body.get("language"), body.get("init_data") or "")
    if method == "POST" and path == "/api/login/telegram":
        return 200, db.login_telegram(body.get("init_data") or "")
    if method == "POST" and path == "/api/logout":
        return 200, {"ok": True}

    require(user)
    match = re.fullmatch(r"/api/cashier/receipts/(\d+)/language", path)
    if method == "POST" and match:
        require(user, "cashier", "admin")
        return 200, db.set_receipt_language(user, match.group(1), body.get("language"))
    if method == "GET" and path == "/api/me":
        data = dict(user)
        data["cafe"] = db.get_cafe()
        data["today"] = i18n.today_str()
        return 200, data
    if method == "POST" and path == "/api/language":
        return 200, db.set_language(user, body.get("language"))

    if user["role"] == "waiter":
        if method == "GET" and path == "/api/work":
            return 200, db.work(user)
        if method == "GET" and path == "/api/waiter/menu":
            return 200, db.waiter_menu()
        match = re.fullmatch(r"/api/waiter/tables/(\d+)/take", path)
        if method == "POST" and match:
            return 200, db.take_table(user, match.group(1))
        match = re.fullmatch(r"/api/waiter/tables/(\d+)/bill", path)
        if method == "POST" and match:
            return 200, db.send_bill(user, match.group(1))
        if method == "POST" and path == "/api/waiter/checks":
            return 200, db.place_waiter_check(
                user,
                body.get("table_label") or "",
                body.get("items") or [],
                body.get("note") or "",
            )
        if method == "POST" and path == "/api/waiter/orders":
            return 200, db.create_order(user, body.get("table_id"), body.get("items") or [], body.get("note") or "")
        match = re.fullmatch(r"/api/waiter/orders/(\d+)/cancel", path)
        if method == "POST" and match:
            return 200, db.cancel_order(user, match.group(1))
        match = re.fullmatch(r"/api/waiter/orders/(\d+)/served", path)
        if method == "POST" and match:
            return 200, db.serve_order(user, match.group(1))
        match = re.fullmatch(r"/api/waiter/orders/(\d+)/accept", path)
        if method == "POST" and match:
            return 200, db.accept_order(user, match.group(1))
        match = re.fullmatch(r"/api/waiter/orders/(\d+)/send-check", path)
        if method == "POST" and match:
            return 200, db.send_order_check(user, match.group(1))

    if user["role"] == "cook":
        if method == "GET" and path == "/api/work":
            return 200, db.work(user)
        match = re.fullmatch(r"/api/cook/orders/(\d+)/take", path)
        if method == "POST" and match:
            return 200, db.cook_take(user, match.group(1))
        match = re.fullmatch(r"/api/cook/orders/(\d+)/ready", path)
        if method == "POST" and match:
            return 200, db.cook_ready(user, match.group(1))
        if method == "POST" and path == "/api/cook/purchases":
            return 200, db.add_expense(user, body.get("title"), body.get("amount"), "purchase")

    if user["role"] == "cashier":
        if method == "GET" and path == "/api/work":
            return 200, db.work(user)
        match = re.fullmatch(r"/api/cashier/tables/(\d+)/receipt", path)
        if method == "POST" and match:
            return 200, db.open_receipt(user, match.group(1), body.get("language"))
        match = re.fullmatch(r"/api/cashier/tables/(\d+)/pay", path)
        if method == "POST" and match:
            return 200, db.pay_table(user, match.group(1))
        if method == "POST" and path == "/api/cashier/expenses":
            return 200, db.add_expense(user, body.get("title"), body.get("amount"), "expense")

    if user["kind"] == "staff":
        if method == "GET" and path == "/api/notifications":
            return 200, db.list_notifications(user)
        if method == "POST" and path == "/api/notifications/read":
            db.mark_notifications_read(user)
            return 200, {"ok": True}

    if user["role"] == "admin":
        if method == "GET" and path == "/api/admin/messages":
            return 200, db.list_events(
                user["language"],
                q1(query, "date", i18n.today_str()),
                q1(query, "role"),
                q1(query, "waiter_id") or None,
                q1(query, "table"),
            )
        if method == "GET" and path == "/api/admin/staff":
            return 200, db.list_staff()
        if method == "POST" and path == "/api/admin/staff":
            return 200, db.create_staff(user, body.get("name"), body.get("role"), body.get("salary"))
        match = re.fullmatch(r"/api/admin/staff/(\d+)", path)
        if method == "PATCH" and match:
            return 200, db.update_staff(
                user, match.group(1), body.get("name"), body.get("role"), body.get("salary"), body.get("active", True)
            )
        if method == "GET" and path == "/api/admin/salary":
            return 200, db.list_salary()
        if method == "POST" and path == "/api/admin/salary":
            return 200, db.save_salary(
                user, None, body.get("staff_id"), body.get("pay_date"), body.get("amount"), body.get("note")
            )
        match = re.fullmatch(r"/api/admin/salary/(\d+)", path)
        if method == "PATCH" and match:
            return 200, db.save_salary(
                user, match.group(1), body.get("staff_id"), body.get("pay_date"), body.get("amount"), body.get("note")
            )
        if method == "GET" and path == "/api/admin/overview":
            return 200, db.overview(user["language"], q1(query, "date", i18n.today_str()), q1(query, "q"))
        if method == "GET" and path == "/api/admin/dishes":
            return 200, db.list_dishes()
        if method == "POST" and path == "/api/admin/dishes":
            return 200, db.save_dish(None, **dish_fields(body))
        match = re.fullmatch(r"/api/admin/dishes/(\d+)", path)
        if method == "PATCH" and match:
            return 200, db.save_dish(int(match.group(1)), **dish_fields(body))
        if method == "GET" and path == "/api/admin/tables":
            return 200, db.list_tables()
        if method == "POST" and path == "/api/admin/tables":
            return 200, db.create_table(body.get("label") or "")
        match = re.fullmatch(r"/api/admin/tables/(\d+)", path)
        if method == "DELETE" and match:
            db.delete_table(match.group(1))
            return 200, {"ok": True}
        if method == "PUT" and path == "/api/admin/cafe":
            return 200, db.set_cafe(body.get("name_tg"), body.get("name_ru"), body.get("name_en"))
        if method == "POST" and path == "/api/admin/password":
            db.change_password(user["id"], body.get("old_password") or "", body.get("new_password") or "")
            return 200, {"ok": True}
        if method == "GET" and path == "/api/admin/admins":
            return 200, db.list_admins()
        if method == "POST" and path == "/api/admin/admins":
            return 200, db.add_admin(user, body.get("login") or "", body.get("password") or "")
        match = re.fullmatch(r"/api/admin/orders/(\d+)/cancel", path)
        if method == "POST" and match:
            return 200, db.cancel_order(user, match.group(1))

    if path == "/api/work" or path.startswith(("/api/admin/", "/api/waiter/", "/api/cook/", "/api/cashier/")):
        raise db.ApiError("forbidden", 403)
    raise db.ApiError("not_found", 404)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.route("GET")

    def do_OPTIONS(self):
        self.route("OPTIONS")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

    def route(self, method):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            if method == "OPTIONS":
                self.send_response(204)
                self.send_cors()
                self.end_headers()
                return
            if method == "GET" and path in ("/health", "/ready"):
                self.route_api(method, path, parse_qs(parsed.query))
                return
            if method == "GET" and path.startswith("/api/media/"):
                self.route_media(path[len("/api/media/"):])
                return
            if method == "GET" and path == "/api/speed":
                try:
                    size = int((parse_qs(parsed.query).get("bytes") or ["524288"])[0])
                except ValueError:
                    size = 524288
                size = max(1024, min(size, 1048576))
                blob = bytes(size)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(blob)))
                self.send_header("Cache-Control", "no-store")
                self.send_cors()
                self.end_headers()
                self.wfile.write(blob)
                return
            if path.startswith("/api/"):
                self.route_api(method, path, parse_qs(parsed.query))
            elif method == "GET":
                self.route_static(path)
            else:
                self.send_error(404)
        except BrokenPipeError:
            return

    def route_api(self, method, path, query):
        try:
            body = self.read_json() if method in ("POST", "PATCH", "PUT") else {}
            token = ""
            header = self.headers.get("Authorization") or ""
            if header.startswith("Bearer "):
                token = header[7:].strip()
            if method == "POST" and path.startswith("/api/login") and not login_allowed(self.client_address[0]):
                raise db.ApiError("rate_limited", 429)
            if method == "POST" and path == "/api/logout":
                db.logout(token)
            user = None if path.startswith("/api/login") or path in ("/health", "/ready", "/api/health") else db.user_from_token(token)
            status, payload = dispatch(method, path, query, body, user)
            self.send_json(status, payload)
        except db.ApiError as exc:
            self.send_json(exc.status, {"error": exc.code})
        except Exception:
            if not remote_db():
                traceback.print_exc()
            self.send_json(500, {"error": "generic"})

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or length > 8_000_000:
            raise db.ApiError("bad_json")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise db.ApiError("bad_json")
        if not isinstance(data, dict):
            raise db.ApiError("bad_json")
        return data

    def send_cors(self):
        origin = allowed_origin(self.headers.get("Origin"))
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_cors()
        self.end_headers()
        self.wfile.write(body)

    def route_media(self, object_key):
        import media

        key = media._safe_key(object_key)
        if not key:
            self.send_error(404)
            return
        with db.connect() as conn:
            row = conn.execute(
                "SELECT id FROM dishes WHERE photo_public_id=?",
                (key,),
            ).fetchone()
        if not row:
            self.send_error(404)
            return
        try:
            data, content_type = media.read_object(key)
        except Exception:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_cors()
        self.end_headers()
        self.wfile.write(data)

    def route_static(self, path):
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        rel = "index.html" if path == "/" else path.lstrip("/")
        if ".." in rel.split("/"):
            self.send_error(404)
            return
        file = (PUBLIC / rel).resolve()
        if not str(file).startswith(str(PUBLIC.resolve())) or not file.is_file():
            self.send_error(404)
            return
        data = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(file.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args))


def handle_update(update):
    message = update.get("message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    if not chat.get("id") or not text.startswith("/start"):
        return
    person = message.get("from") or {}
    staff = db.staff_by_telegram(person.get("id"))
    lang = staff["language"] if staff else "tg"
    body = i18n.t(lang, "bot_start")
    markup = None
    url = os.environ.get("WEBAPP_URL", "").strip()
    if url.startswith("https://"):
        markup = {
            "inline_keyboard": [[{"text": i18n.t(lang, "bot_open"), "web_app": {"url": url}}]]
        }
    elif url:
        body = body + "\n" + url
    tg.send_message(chat["id"], body, markup)


def bot_loop(stop):
    offset = None
    while not stop.is_set():
        if not tg.bot_token():
            stop.wait(5)
            continue
        try:
            payload = {"timeout": 25}
            if offset is not None:
                payload["offset"] = offset
            data = tg.api("getUpdates", payload)
            for update in (data or {}).get("result") or []:
                offset = update["update_id"] + 1
                handle_update(update)
        except Exception as exc:
            print("Telegram updates:", exc)
            stop.wait(3)


def make_server(host, port):
    ThreadingHTTPServer.allow_reuse_address = True
    return ThreadingHTTPServer((host, port), Handler)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    prepare()
    port = int(os.environ.get("PORT") or "3000")
    stop = threading.Event()
    if should_run_bot():
        threading.Thread(target=bot_loop, args=(stop,), daemon=True).start()
    httpd = make_server("0.0.0.0", port)

    def stop_server(*_args):
        stop.set()
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop_server)
    signal.signal(signal.SIGINT, stop_server)
    print(f"Cafe Mini App: http://127.0.0.1:{port}")
    print("Admin login:", os.environ.get("ADMIN_LOGIN") or "admin")
    if not tg.bot_token():
        print("BOT_TOKEN is empty. Open the app in a browser. Alerts stay inside the app.")
    try:
        httpd.serve_forever()
    finally:
        stop.set()
        httpd.server_close()


if __name__ == "__main__":
    main()
