"""Cafe data and the rules from the specification."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import i18n
import media
import tg
from store import open_connection, using_postgres

ROOT = Path(__file__).resolve().parent
_LOCK = threading.RLock()
ROLES = ("waiter", "cook", "cashier")
BILL_FROM = ("new", "kitchen", "ready", "served")
ADMIN_CANCEL = ("new", "kitchen", "ready", "served", "bill")


class ApiError(Exception):
    def __init__(self, code, status=400):
        super().__init__(code)
        self.code = code
        self.status = status


@contextmanager
def connect():
    with _LOCK:
        conn = open_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS admins (
  id INTEGER PRIMARY KEY,
  login TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  language TEXT NOT NULL DEFAULT 'tg' CHECK (language IN ('tg','ru','en')),
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS staff (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('waiter','cook','cashier')),
  salary_minor INTEGER NOT NULL DEFAULT 0 CHECK (salary_minor >= 0),
  language TEXT NOT NULL DEFAULT 'tg' CHECK (language IN ('tg','ru','en')),
  active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
  telegram_user_id TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('admin','staff')),
  user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cafe (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  name_tg TEXT NOT NULL,
  name_ru TEXT NOT NULL DEFAULT '',
  name_en TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS dishes (
  id INTEGER PRIMARY KEY,
  name_tg TEXT NOT NULL,
  name_ru TEXT NOT NULL DEFAULT '',
  name_en TEXT NOT NULL DEFAULT '',
  price_minor INTEGER NOT NULL CHECK (price_minor >= 0),
  section_tg TEXT NOT NULL,
  section_ru TEXT NOT NULL DEFAULT '',
  section_en TEXT NOT NULL DEFAULT '',
  photo TEXT NOT NULL DEFAULT '',
  photo_public_id TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);
CREATE TABLE IF NOT EXISTS tables (
  id INTEGER PRIMARY KEY,
  label TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'free' CHECK (status IN ('free','busy','bill')),
  waiter_id INTEGER REFERENCES staff(id),
  bill_at TEXT
);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY,
  table_id INTEGER NOT NULL REFERENCES tables(id),
  table_label TEXT NOT NULL,
  waiter_id INTEGER NOT NULL REFERENCES staff(id),
  waiter_name TEXT NOT NULL,
  cook_id INTEGER REFERENCES staff(id),
  cook_name TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('new','kitchen','ready','served','bill','closed','cancelled')),
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  dish_id INTEGER,
  name_tg TEXT NOT NULL,
  name_ru TEXT NOT NULL DEFAULT '',
  name_en TEXT NOT NULL DEFAULT '',
  qty INTEGER NOT NULL CHECK (qty > 0),
  price_minor INTEGER NOT NULL CHECK (price_minor >= 0)
);
CREATE TABLE IF NOT EXISTS receipts (
  id INTEGER PRIMARY KEY,
  table_id INTEGER REFERENCES tables(id),
  table_label TEXT NOT NULL,
  waiter_id INTEGER,
  waiter_name TEXT NOT NULL DEFAULT '',
  cashier_id INTEGER,
  cashier_name TEXT NOT NULL DEFAULT '',
  total_minor INTEGER NOT NULL CHECK (total_minor >= 0),
  language TEXT NOT NULL CHECK (language IN ('tg','ru','en')),
  paid INTEGER NOT NULL DEFAULT 0 CHECK (paid IN (0,1)),
  created_at TEXT NOT NULL,
  paid_at TEXT,
  released INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS salary_payments (
  id INTEGER PRIMARY KEY,
  staff_id INTEGER NOT NULL REFERENCES staff(id),
  staff_name TEXT NOT NULL,
  pay_date TEXT NOT NULL,
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  note TEXT NOT NULL DEFAULT '',
  admin_id INTEGER NOT NULL,
  admin_name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  type TEXT NOT NULL,
  created_at TEXT NOT NULL,
  actor_kind TEXT NOT NULL DEFAULT '',
  actor_id INTEGER,
  actor_name TEXT NOT NULL DEFAULT '',
  actor_role TEXT NOT NULL DEFAULT '',
  order_id INTEGER,
  table_id INTEGER,
  table_label TEXT NOT NULL DEFAULT '',
  receipt_id INTEGER,
  waiter_id INTEGER,
  waiter_name TEXT NOT NULL DEFAULT '',
  cook_id INTEGER,
  cashier_id INTEGER,
  audience TEXT NOT NULL DEFAULT 'none',
  audience_name TEXT NOT NULL DEFAULT '',
  payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY,
  staff_id INTEGER NOT NULL REFERENCES staff(id),
  event_id INTEGER NOT NULL REFERENCES events(id),
  created_at TEXT NOT NULL,
  read_at TEXT
);
CREATE TABLE IF NOT EXISTS counters (
  name TEXT PRIMARY KEY,
  value INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_table ON orders(table_id, status);
CREATE INDEX IF NOT EXISTS idx_orders_waiter ON orders(waiter_id, status);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(created_at);
CREATE INDEX IF NOT EXISTS idx_notes_staff ON notifications(staff_id, read_at);
CREATE TABLE IF NOT EXISTS expenses (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('purchase','expense')),
  title TEXT NOT NULL,
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  staff_id INTEGER,
  staff_name TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_expenses_staff ON expenses(staff_id, id);
"""


def postgres_schema_ready(conn):
    row = conn.execute(
        """
        SELECT COUNT(*) AS c
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'dishes'
        """
    ).fetchone()
    return bool(row and row["c"])


def init():
    with connect() as conn:
        if using_postgres():
            if not postgres_schema_ready(conn):
                raise SystemExit(
                    "PostgreSQL schema is missing. Run python scripts/migrate.py --check, "
                    "then apply migrations only after confirmation."
                )
            _seed_defaults(conn)
            _fill_known_photos(conn)
            _ensure_admin(conn)
            return
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        _seed_defaults(conn)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(dishes)")}
        if "photo" not in columns:
            conn.execute("ALTER TABLE dishes ADD COLUMN photo TEXT NOT NULL DEFAULT ''")
        if "photo_public_id" not in columns:
            conn.execute("ALTER TABLE dishes ADD COLUMN photo_public_id TEXT NOT NULL DEFAULT ''")
        receipt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(receipts)")}
        if "released" not in receipt_columns:
            conn.execute("ALTER TABLE receipts ADD COLUMN released INTEGER NOT NULL DEFAULT 1")
        _fill_known_photos(conn)
        _ensure_admin(conn)


def _seed_defaults(conn):
    conn.execute(
        "INSERT OR IGNORE INTO cafe(id, name_tg, name_ru, name_en) VALUES (1, 'Кафе', 'Кафе', 'Cafe')"
    )
    conn.execute("INSERT OR IGNORE INTO counters(name, value) VALUES ('order', 1000)")
    conn.execute("INSERT OR IGNORE INTO counters(name, value) VALUES ('receipt', 0)")


def _ensure_admin(conn):
    count = conn.execute("SELECT COUNT(*) AS c FROM admins").fetchone()["c"]
    if count == 0:
        login = (os.environ.get("ADMIN_LOGIN") or "admin").strip() or "admin"
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if len(password) < 4:
            raise SystemExit("ADMIN_PASSWORD is missing. Set it in .env")
        conn.execute(
            "INSERT INTO admins(login, password_hash, language, created_at) VALUES (?,?, 'tg', ?)",
            (login, hash_password(password), i18n.now_iso()),
        )


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        digest = hashlib.scrypt(
            password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32
        )
        return hmac.compare_digest(digest, bytes.fromhex(digest_hex))
    except (ValueError, TypeError):
        return False


def deliver(messages):
    for chat_id, text in messages or []:
        try:
            tg.send_message(chat_id, text)
        except Exception as exc:
            print("Telegram:", exc)


def somoni(minor):
    return int(minor) / 100


def parse_minor(value, code, positive=False):
    if isinstance(value, str):
        value = value.strip().replace(" ", "").replace(",", ".")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(code)
    if number != number or number in (float("inf"), float("-inf")):
        raise ApiError(code)
    minor = int(round(number * 100))
    if minor < 0 or minor > 100_000_000:
        raise ApiError(code)
    if positive and minor <= 0:
        raise ApiError(code)
    return minor


def clean_text(value, max_len, empty_code, long_code, required=True):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError("bad_json")
    value = " ".join(value.split())
    if required and not value:
        raise ApiError(empty_code)
    if len(value) > max_len:
        raise ApiError(long_code)
    return value


def as_int(value, code="bad_json"):
    try:
        if isinstance(value, bool) or value is None or isinstance(value, float):
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise ApiError(code)


def as_bool(value, default=True):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(int(value))
    if isinstance(value, str):
        return value.strip().lower() not in ("0", "false", "no", "off", "")
    return default


def check_role(role):
    if role not in ROLES:
        raise ApiError("role_invalid")
    return role


def check_lang(lang):
    if lang not in i18n.LANGS:
        raise ApiError("bad_language")
    return lang


def check_date(value):
    if not isinstance(value, str):
        raise ApiError("bad_date")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ApiError("bad_date")
    return value


def day_range(date_str):
    check_date(date_str)
    year, month, day = (int(part) for part in date_str.split("-"))
    start = datetime(year, month, day, tzinfo=i18n.TZ)
    end = start + timedelta(days=1)
    return start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")


def label_key(label):
    nums = re.findall(r"\d+", label or "")
    return (int(nums[0]) if nums else 10**9, (label or "").casefold())


def _next(conn, name):
    table = "orders" if name == "order" else "receipts"
    conn.execute("UPDATE counters SET value = value + 1 WHERE name=?", (name,))
    value = int(conn.execute("SELECT value FROM counters WHERE name=?", (name,)).fetchone()["value"])
    row = conn.execute(f"SELECT MAX(id) AS m FROM {table}").fetchone()
    max_id = int(row["m"] or 0)
    if value <= max_id:
        value = max_id + 1
        conn.execute("UPDATE counters SET value=? WHERE name=?", (value, name))
    return value


def _session(conn, kind, user_id):
    token = secrets.token_urlsafe(32)
    created = i18n.now()
    expires = (created + timedelta(days=30)).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO sessions(token, kind, user_id, created_at, expires_at) VALUES (?,?,?,?,?)",
        (token, kind, user_id, created.isoformat(timespec="seconds"), expires),
    )
    return token


def _unread(conn, staff_id):
    return int(
        conn.execute(
            "SELECT COUNT(*) AS c FROM notifications WHERE staff_id=? AND read_at IS NULL",
            (staff_id,),
        ).fetchone()["c"]
    )


def _staff_public(row, unread=0, with_salary=False):
    data = {
        "kind": "staff",
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "language": row["language"],
        "active": bool(row["active"]),
        "telegram_linked": bool(row["telegram_user_id"]),
        "unread": unread,
    }
    if with_salary:
        data["salary"] = somoni(row["salary_minor"])
    return data


def _admin_public(row):
    return {
        "kind": "admin",
        "id": row["id"],
        "name": row["login"],
        "login": row["login"],
        "role": "admin",
        "language": row["language"],
        "unread": 0,
    }


def _cafe(conn):
    row = conn.execute("SELECT * FROM cafe WHERE id=1").fetchone()
    return {
        "name_tg": row["name_tg"],
        "name_ru": row["name_ru"],
        "name_en": row["name_en"],
        "today": i18n.today_str(),
    }


def _name_taken(conn, name, staff_id=None):
    folded = name.casefold()
    for row in conn.execute("SELECT id, name FROM staff").fetchall():
        if staff_id and row["id"] == staff_id:
            continue
        if row["name"].casefold() == folded:
            return True
    return False


def _label_taken(conn, label, table_id=None):
    folded = label.casefold()
    for row in conn.execute("SELECT id, label FROM tables").fetchall():
        if table_id and row["id"] == table_id:
            continue
        if row["label"].casefold() == folded:
            return True
    return False


def _table(conn, table_id):
    row = conn.execute("SELECT * FROM tables WHERE id=?", (table_id,)).fetchone()
    if not row:
        raise ApiError("not_found", 404)
    return row


def _order(conn, order_id):
    row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not row:
        raise ApiError("not_found", 404)
    return row


def _item_rows(conn, order_id):
    return conn.execute(
        "SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order_id,)
    ).fetchall()


def _order_total(conn, order_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(qty * price_minor), 0) AS s FROM order_items WHERE order_id=?",
        (order_id,),
    ).fetchone()
    return int(row["s"] or 0)


def _table_bill_total(conn, table_id):
    row = conn.execute(
        """
        SELECT COALESCE(SUM(oi.qty * oi.price_minor), 0) AS s
        FROM order_items oi
        JOIN orders o ON o.id = oi.order_id
        WHERE o.table_id=? AND o.status='bill'
        """,
        (table_id,),
    ).fetchone()
    return int(row["s"] or 0)


def _items_public(conn, order_id, with_price):
    items = []
    for row in _item_rows(conn, order_id):
        photo = ""
        if row["dish_id"]:
            dish = conn.execute("SELECT photo FROM dishes WHERE id=?", (row["dish_id"],)).fetchone()
            photo = dish["photo"] if dish and dish["photo"] else ""
        item = {
            "qty": row["qty"],
            "name_tg": row["name_tg"],
            "name_ru": row["name_ru"],
            "name_en": row["name_en"],
            "photo": photo,
        }
        if with_price:
            item["price"] = somoni(row["price_minor"])
        items.append(item)
    return items


def _order_public(conn, order_id, with_price=True):
    row = _order(conn, order_id)
    data = {
        "id": row["id"],
        "table_id": row["table_id"],
        "table_label": row["table_label"],
        "waiter_id": row["waiter_id"],
        "waiter_name": row["waiter_name"],
        "cook_name": row["cook_name"] or "",
        "status": row["status"],
        "note": row["note"],
        "time_text": i18n.fmt_dt(row["created_at"]),
        "items": _items_public(conn, order_id, with_price),
    }
    if with_price:
        data["total"] = somoni(_order_total(conn, order_id))
    return data


def _event(conn, kind, actor, payload, audience="none", audience_name="", order_id=None,
           table_id=None, table_label="", receipt_id=None, waiter_id=None, waiter_name="",
           cook_id=None, cashier_id=None):
    body = dict(payload)
    body["type"] = kind
    body["audience"] = audience
    body["audience_name"] = audience_name
    if order_id is not None:
        body["order_id"] = order_id
    if receipt_id is not None:
        body["receipt_id"] = receipt_id
    body["table_label"] = table_label or body.get("table_label") or ""
    cur = conn.execute(
        """
        INSERT INTO events (
          type, created_at, actor_kind, actor_id, actor_name, actor_role,
          order_id, table_id, table_label, receipt_id, waiter_id, waiter_name,
          cook_id, cashier_id, audience, audience_name, payload
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            kind,
            i18n.now_iso(),
            actor.get("kind") if actor else "",
            actor.get("id") if actor else None,
            actor.get("name") if actor else "",
            actor.get("role") if actor else "",
            order_id,
            table_id,
            table_label or "",
            receipt_id,
            waiter_id,
            waiter_name or "",
            cook_id,
            cashier_id,
            audience,
            audience_name or "",
            json.dumps(body, ensure_ascii=False),
        ),
    )
    return cur.lastrowid


def _ids(conn, role):
    rows = conn.execute(
        "SELECT id FROM staff WHERE role=? AND active=1 ORDER BY id", (role,)
    ).fetchall()
    return [row["id"] for row in rows]


def _notify(conn, event_id, staff_ids):
    row = conn.execute("SELECT payload FROM events WHERE id=?", (event_id,)).fetchone()
    payload = json.loads(row["payload"])
    messages = []
    seen = set()
    for staff_id in staff_ids:
        if not staff_id or staff_id in seen:
            continue
        seen.add(staff_id)
        staff = conn.execute(
            "SELECT * FROM staff WHERE id=? AND active=1", (staff_id,)
        ).fetchone()
        if not staff:
            continue
        conn.execute(
            "INSERT INTO notifications(staff_id, event_id, created_at) VALUES (?,?,?)",
            (staff["id"], event_id, i18n.now_iso()),
        )
        if staff["telegram_user_id"]:
            messages.append((staff["telegram_user_id"], i18n.render_event(payload, staff["language"])))
    return messages


def _event_item_payload(conn, order_id):
    return [
        {
            "qty": row["qty"],
            "name_tg": row["name_tg"],
            "name_ru": row["name_ru"],
            "name_en": row["name_en"],
        }
        for row in _item_rows(conn, order_id)
    ]


def _receipt_public(conn, receipt_id):
    row = conn.execute("SELECT * FROM receipts WHERE id=?", (receipt_id,)).fetchone()
    if not row:
        raise ApiError("not_found", 404)
    cafe = conn.execute("SELECT * FROM cafe WHERE id=1").fetchone()
    lang = row["language"]
    return {
        "id": row["id"],
        "table_id": row["table_id"],
        "table_label": row["table_label"],
        "waiter_name": row["waiter_name"],
        "cashier_name": row["cashier_name"] or "",
        "total": somoni(row["total_minor"]),
        "language": lang,
        "paid": bool(row["paid"]),
        "created_at": row["created_at"],
        "time_text": i18n.fmt_dt(row["created_at"]),
        "cafe_name": i18n.pick_name(dict(cafe), lang),
        "paid_at": row["paid_at"] or "",
    }


def _dish_public(row):
    return {
        "id": row["id"],
        "name_tg": row["name_tg"],
        "name_ru": row["name_ru"],
        "name_en": row["name_en"],
        "section_tg": row["section_tg"],
        "section_ru": row["section_ru"],
        "section_en": row["section_en"],
        "photo": row["photo"] or "",
        "price": somoni(row["price_minor"]),
        "active": bool(row["active"]),
    }


def _known_photo(names):
    text = " ".join(names).casefold()
    if any(word in text for word in ("шӯрбо", "шурбо", "суп", "soup")):
        return "/img/soup.jpg"
    if any(word in text for word in ("чой", "чай", "tea")):
        return "/img/tea.jpg"
    return ""


def _fill_known_photos(conn):
    rows = conn.execute("SELECT id, name_tg, name_ru, name_en, photo FROM dishes").fetchall()
    for row in rows:
        if (row["photo"] or "").strip():
            continue
        photo = _known_photo((row["name_tg"], row["name_ru"], row["name_en"]))
        if photo:
            conn.execute("UPDATE dishes SET photo=? WHERE id=?", (photo, row["id"]))


def _decode_dish_photo(photo):
    if not isinstance(photo, str):
        raise ApiError("photo_invalid")
    photo = photo.strip()
    if not photo:
        return None
    match = re.fullmatch(r"data:image/(jpeg|jpg|png|webp);base64,([A-Za-z0-9+/=\s]+)", photo)
    if not match:
        raise ApiError("photo_invalid")
    try:
        raw = base64.b64decode("".join(match.group(2).split()), validate=True)
    except (ValueError, TypeError):
        raise ApiError("photo_invalid")
    if len(raw) < 32 or len(raw) > media.photo_max_bytes():
        raise ApiError("photo_big")
    kind = match.group(1)
    if kind in ("jpeg", "jpg") and not raw.startswith(b"\xff\xd8\xff"):
        raise ApiError("photo_invalid")
    if kind == "png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ApiError("photo_invalid")
    if kind == "webp" and not (raw.startswith(b"RIFF") and raw[8:12] == b"WEBP"):
        raise ApiError("photo_invalid")
    ext = "jpg" if kind in ("jpeg", "jpg") else kind
    return raw, ext


def _store_dish_photo(dish_id, photo, current_photo="", current_public_id=""):
    if not isinstance(photo, str):
        raise ApiError("photo_invalid")
    photo = photo.strip()
    if not photo:
        return "", "", False
    kept = re.fullmatch(r"/img/(?:soup|tea)\.jpg|/img/dishes/\d+\.(?:jpg|png|webp)", photo)
    if kept:
        return photo, current_public_id if photo == current_photo else "", False
    if photo == current_photo and (
        photo.startswith("https://") or photo.startswith("/api/media/")
    ):
        return photo, current_public_id, False
    decoded = _decode_dish_photo(photo)
    raw, ext = decoded
    try:
        url, public_id = media.store_bytes(dish_id, raw, ext)
    except ValueError:
        raise ApiError("photo_invalid")
    except Exception:
        raise ApiError("photo_store", 502)
    return url, public_id, True


def _table_public(conn, row):
    waiter_name = ""
    if row["waiter_id"]:
        staff = conn.execute("SELECT name FROM staff WHERE id=?", (row["waiter_id"],)).fetchone()
        waiter_name = staff["name"] if staff else ""
    return {
        "id": row["id"],
        "label": row["label"],
        "status": row["status"],
        "waiter_id": row["waiter_id"],
        "waiter_name": waiter_name,
    }


def user_from_token(token):
    if not token:
        return None
    with connect() as conn:
        session = conn.execute("SELECT * FROM sessions WHERE token=?", (token,)).fetchone()
        if not session:
            return None
        if session["expires_at"] <= i18n.now_iso():
            conn.execute("DELETE FROM sessions WHERE token=?", (token,))
            return None
        if session["kind"] == "admin":
            row = conn.execute("SELECT * FROM admins WHERE id=?", (session["user_id"],)).fetchone()
            if not row:
                return None
            return _admin_public(row)
        row = conn.execute(
            "SELECT * FROM staff WHERE id=? AND active=1", (session["user_id"],)
        ).fetchone()
        if not row:
            return None
        return _staff_public(row, _unread(conn, row["id"]), with_salary=False)


def logout(token):
    if not token:
        return
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token=?", (token,))


def login_admin(login, password, language=None):
    if not isinstance(login, str):
        login = ""
    login = " ".join(login.split())
    if not login or len(login) > 40 or not isinstance(password, str) or not password or len(password) > 200:
        raise ApiError("bad_login", 401)
    with connect() as conn:
        found = None
        for row in conn.execute("SELECT * FROM admins").fetchall():
            if row["login"].casefold() == login.casefold():
                found = row
                break
        if not found or not verify_password(password, found["password_hash"]):
            raise ApiError("bad_login", 401)
        lang = found["language"]
        if language in i18n.LANGS:
            conn.execute("UPDATE admins SET language=? WHERE id=?", (language, found["id"]))
            lang = language
        token = _session(conn, "admin", found["id"])
        user = _admin_public(found)
        user["language"] = lang
    return {"token": token, "user": user}


def login_staff(staff_id, language=None, init_data=""):
    staff_id = as_int(staff_id, "not_found")
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM staff WHERE id=? AND active=1", (staff_id,)
        ).fetchone()
        if not row:
            raise ApiError("not_found", 404)
        if language:
            check_lang(language)
            conn.execute("UPDATE staff SET language=? WHERE id=?", (language, staff_id))
        telegram_user = tg.verify_init_data(init_data or "")
        if telegram_user:
            telegram_id = str(telegram_user["id"])
            conn.execute(
                "UPDATE staff SET telegram_user_id=NULL WHERE telegram_user_id=? AND id!=?",
                (telegram_id, staff_id),
            )
            conn.execute(
                "UPDATE staff SET telegram_user_id=? WHERE id=?",
                (telegram_id, staff_id),
            )
        token = _session(conn, "staff", staff_id)
        row = conn.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
        user = _staff_public(row, _unread(conn, staff_id), with_salary=False)
    return {"token": token, "user": user}


def login_telegram(init_data):
    telegram_user = tg.verify_init_data(init_data or "")
    if not telegram_user:
        raise ApiError("session", 401)
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM staff WHERE telegram_user_id=? AND active=1",
            (str(telegram_user["id"]),),
        ).fetchone()
        if not row:
            raise ApiError("session", 401)
        token = _session(conn, "staff", row["id"])
        user = _staff_public(row, _unread(conn, row["id"]), with_salary=False)
    return {"token": token, "user": user}


def set_language(user, language):
    check_lang(language)
    with connect() as conn:
        if user["kind"] == "admin":
            conn.execute("UPDATE admins SET language=? WHERE id=?", (language, user["id"]))
        else:
            conn.execute("UPDATE staff SET language=? WHERE id=?", (language, user["id"]))
    updated = dict(user)
    updated["language"] = language
    return updated


def get_cafe():
    with connect() as conn:
        return _cafe(conn)


def set_cafe(name_tg, name_ru, name_en):
    name_tg = clean_text(name_tg, 80, "tg_name_required", "name_long")
    name_ru = clean_text(name_ru or "", 80, "name_long", "name_long", required=False)
    name_en = clean_text(name_en or "", 80, "name_long", "name_long", required=False)
    with connect() as conn:
        conn.execute(
            "UPDATE cafe SET name_tg=?, name_ru=?, name_en=? WHERE id=1",
            (name_tg, name_ru, name_en),
        )
        return _cafe(conn)


def staff_by_telegram(telegram_id):
    if not telegram_id:
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM staff WHERE telegram_user_id=? AND active=1",
            (str(telegram_id),),
        ).fetchone()
        if not row:
            return None
        return _staff_public(row, _unread(conn, row["id"]), with_salary=False)


def list_staff():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM staff").fetchall()
        rows = sorted(rows, key=lambda row: row["name"].casefold())
        return [_staff_public(row, 0, with_salary=True) for row in rows]


def staff_options():
    return [
        {"id": row["id"], "name": row["name"], "role": row["role"]}
        for row in list_staff()
        if row["active"]
    ]


def create_staff(actor, name, role, salary):
    name = clean_text(name, 80, "name_required", "name_long")
    role = check_role(role)
    salary_minor = parse_minor(salary if salary not in (None, "") else 0, "amount_invalid")
    with connect() as conn:
        if _name_taken(conn, name):
            raise ApiError("duplicate_name")
        cur = conn.execute(
            """
            INSERT INTO staff(name, role, salary_minor, language, active, created_at)
            VALUES (?,?,?,'tg',1,?)
            """,
            (name, role, salary_minor, i18n.now_iso()),
        )
        _event(
            conn,
            "staff_added",
            actor,
            {"staff_name": name, "staff_role": role, "salary_minor": salary_minor},
        )
        row = conn.execute("SELECT * FROM staff WHERE id=?", (cur.lastrowid,)).fetchone()
        return _staff_public(row, 0, with_salary=True)


def update_staff(actor, staff_id, name, role, salary, active):
    staff_id = as_int(staff_id, "not_found")
    name = clean_text(name, 80, "name_required", "name_long")
    role = check_role(role)
    salary_minor = parse_minor(salary if salary not in (None, "") else 0, "amount_invalid")
    active_flag = 1 if as_bool(active, True) else 0
    with connect() as conn:
        row = conn.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
        if not row:
            raise ApiError("not_found", 404)
        if _name_taken(conn, name, staff_id):
            raise ApiError("duplicate_name")
        conn.execute(
            "UPDATE staff SET name=?, role=?, salary_minor=?, active=? WHERE id=?",
            (name, role, salary_minor, active_flag, staff_id),
        )
        changed = (
            row["name"] != name
            or row["role"] != role
            or row["salary_minor"] != salary_minor
            or row["active"] != active_flag
        )
        if changed:
            if row["active"] and not active_flag:
                kind = "staff_disabled"
            elif not row["active"] and active_flag:
                kind = "staff_enabled"
            else:
                kind = "staff_updated"
            _event(
                conn,
                kind,
                actor,
                {"staff_name": name, "staff_role": role, "salary_minor": salary_minor},
            )
        updated = conn.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
        return _staff_public(updated, 0, with_salary=True)


def list_admins():
    with connect() as conn:
        rows = conn.execute("SELECT id, login FROM admins ORDER BY id").fetchall()
        return [{"id": row["id"], "login": row["login"]} for row in rows]


def add_admin(actor, login, password):
    login = clean_text(login, 40, "login_required", "login_short")
    if len(login) < 3:
        raise ApiError("login_short")
    if not isinstance(password, str) or not (4 <= len(password) <= 200):
        raise ApiError("password_short")
    with connect() as conn:
        rows = conn.execute("SELECT login FROM admins").fetchall()
        if any(row["login"].casefold() == login.casefold() for row in rows):
            raise ApiError("duplicate_login")
        conn.execute(
            "INSERT INTO admins(login, password_hash, language, created_at) VALUES (?,?, 'tg', ?)",
            (login, hash_password(password), i18n.now_iso()),
        )
        _event(conn, "admin_added", actor, {"staff_name": login})
    return {"login": login}


def change_password(admin_id, old, new):
    if not isinstance(new, str) or not (4 <= len(new) <= 200):
        raise ApiError("password_short")
    if not isinstance(old, str) or not old:
        raise ApiError("password_wrong")
    with connect() as conn:
        row = conn.execute("SELECT * FROM admins WHERE id=?", (admin_id,)).fetchone()
        if not row or not verify_password(old, row["password_hash"]):
            raise ApiError("password_wrong")
        conn.execute(
            "UPDATE admins SET password_hash=? WHERE id=?",
            (hash_password(new), admin_id),
        )


def list_dishes():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM dishes").fetchall()
        rows = sorted(rows, key=lambda row: (row["section_tg"].casefold(), row["name_tg"].casefold()))
        return [_dish_public(row) for row in rows]


def _save_dish(conn, dish_id, name_tg, name_ru, name_en, section_tg, section_ru, section_en, price, active, photo=None):
    name_tg = clean_text(name_tg, 80, "tg_name_required", "name_long")
    name_ru = clean_text(name_ru or "", 80, "name_long", "name_long", required=False)
    name_en = clean_text(name_en or "", 80, "name_long", "name_long", required=False)
    section_tg = clean_text(section_tg, 80, "section_required", "name_long")
    section_ru = clean_text(section_ru or "", 80, "name_long", "name_long", required=False)
    section_en = clean_text(section_en or "", 80, "name_long", "name_long", required=False)
    price_minor = parse_minor(price, "price_invalid")
    active_flag = 1 if as_bool(active, True) else 0
    values = (name_tg, name_ru, name_en, price_minor, section_tg, section_ru, section_en, active_flag)
    if dish_id:
        row = conn.execute("SELECT id FROM dishes WHERE id=?", (dish_id,)).fetchone()
        if not row:
            raise ApiError("not_found", 404)
        conn.execute(
            """
            UPDATE dishes
            SET name_tg=?, name_ru=?, name_en=?, price_minor=?, section_tg=?, section_ru=?, section_en=?, active=?
            WHERE id=?
            """,
            (*values, dish_id),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO dishes(
              name_tg, name_ru, name_en, price_minor, section_tg, section_ru, section_en, active
            ) VALUES (?,?,?,?,?,?,?,?)
            """,
            values,
        )
        dish_id = cur.lastrowid
    if photo is not None:
        current = conn.execute(
            "SELECT photo, photo_public_id FROM dishes WHERE id=?", (dish_id,)
        ).fetchone()
        current_photo = (current["photo"] or "") if current else ""
        current_public_id = (current["photo_public_id"] or "") if current else ""
        stored_url = ""
        stored_id = ""
        uploaded = False
        try:
            stored_url, stored_id, uploaded = _store_dish_photo(
                dish_id, photo, current_photo, current_public_id
            )
            conn.execute(
                "UPDATE dishes SET photo=?, photo_public_id=? WHERE id=?",
                (stored_url, stored_id, dish_id),
            )
        except Exception:
            if uploaded and stored_id:
                media.delete_stored(stored_id, stored_url)
            raise
        if current_public_id and current_public_id != stored_id:
            used = conn.execute(
                "SELECT COUNT(*) AS c FROM dishes WHERE photo_public_id=? AND id<>?",
                (current_public_id, dish_id),
            ).fetchone()["c"]
            if used == 0:
                media.delete_stored(current_public_id, current_photo)
        elif current_photo.startswith("/img/dishes/") and current_photo != stored_url:
            media.delete_stored("", current_photo)
    else:
        current = conn.execute("SELECT photo, name_tg, name_ru, name_en FROM dishes WHERE id=?", (dish_id,)).fetchone()
        known = _known_photo((current["name_tg"], current["name_ru"], current["name_en"]))
        stored = (current["photo"] or "").strip()
        if not stored and known:
            conn.execute("UPDATE dishes SET photo=? WHERE id=?", (known, dish_id))
        elif stored in ("/img/soup.jpg", "/img/tea.jpg") and stored != known:
            conn.execute("UPDATE dishes SET photo=? WHERE id=?", (known, dish_id))
    return _dish_public(conn.execute("SELECT * FROM dishes WHERE id=?", (dish_id,)).fetchone())


def save_dish(dish_id, **fields):
    with connect() as conn:
        return _save_dish(conn, dish_id, **fields)


def list_tables():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM tables").fetchall()
        rows = sorted(rows, key=lambda row: label_key(row["label"]))
        return [_table_public(conn, row) for row in rows]


def create_table(label):
    label = clean_text(label, 40, "label_required", "name_long")
    with connect() as conn:
        if _label_taken(conn, label):
            raise ApiError("duplicate_table")
        cur = conn.execute(
            "INSERT INTO tables(label, status, waiter_id, bill_at) VALUES (?, 'free', NULL, NULL)",
            (label,),
        )
        row = conn.execute("SELECT * FROM tables WHERE id=?", (cur.lastrowid,)).fetchone()
        return _table_public(conn, row)


def delete_table(table_id):
    table_id = as_int(table_id, "not_found")
    with connect() as conn:
        table = _table(conn, table_id)
        orders = conn.execute(
            "SELECT COUNT(*) AS c FROM orders WHERE table_id=?", (table_id,)
        ).fetchone()["c"]
        receipts = conn.execute(
            "SELECT COUNT(*) AS c FROM receipts WHERE table_id=?", (table_id,)
        ).fetchone()["c"]
        if orders or receipts:
            raise ApiError("cannot_delete")
        if table["status"] != "free":
            raise ApiError("table_in_use")
        conn.execute("DELETE FROM tables WHERE id=?", (table_id,))


def list_salary():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM salary_payments ORDER BY pay_date DESC, id DESC").fetchall()
        return [_salary_public(row) for row in rows]


def _salary_public(row):
    return {
        "id": row["id"],
        "staff_id": row["staff_id"],
        "staff_name": row["staff_name"],
        "pay_date": row["pay_date"],
        "pay_date_text": i18n.fmt_day(row["pay_date"]),
        "amount": somoni(row["amount_minor"]),
        "note": row["note"],
        "admin_name": row["admin_name"],
        "time_text": i18n.fmt_dt(row["updated_at"]),
    }


def _staff_row(conn, staff_id):
    row = conn.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
    if not row:
        raise ApiError("not_found", 404)
    return row


def save_salary(actor, payment_id, staff_id, pay_date, amount, note):
    staff_id = as_int(staff_id, "not_found")
    pay_date = check_date(pay_date)
    amount_minor = parse_minor(amount, "amount_invalid", positive=True)
    note = clean_text(note or "", 300, "note_long", "note_long", required=False)
    with connect() as conn:
        staff = _staff_row(conn, staff_id)
        now = i18n.now_iso()
        if payment_id:
            payment_id = as_int(payment_id, "not_found")
            current = conn.execute(
                "SELECT * FROM salary_payments WHERE id=?", (payment_id,)
            ).fetchone()
            if not current:
                raise ApiError("not_found", 404)
            conn.execute(
                """
                UPDATE salary_payments
                SET staff_id=?, staff_name=?, pay_date=?, amount_minor=?, note=?, updated_at=?
                WHERE id=?
                """,
                (staff_id, staff["name"], pay_date, amount_minor, note, now, payment_id),
            )
            _event(
                conn,
                "salary_edited",
                actor,
                {
                    "staff_name": staff["name"],
                    "pay_date": pay_date,
                    "amount_minor": amount_minor,
                    "pay_note": note,
                    "prev_minor": current["amount_minor"],
                },
            )
        else:
            cur = conn.execute(
                """
                INSERT INTO salary_payments(
                  staff_id, staff_name, pay_date, amount_minor, note, admin_id, admin_name, created_at, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (staff_id, staff["name"], pay_date, amount_minor, note, actor["id"], actor["name"], now, now),
            )
            payment_id = cur.lastrowid
            _event(
                conn,
                "salary_recorded",
                actor,
                {
                    "staff_name": staff["name"],
                    "pay_date": pay_date,
                    "amount_minor": amount_minor,
                    "pay_note": note,
                },
            )
        row = conn.execute("SELECT * FROM salary_payments WHERE id=?", (payment_id,)).fetchone()
        return _salary_public(row)


def _refresh_bill(conn, table_id):
    table = _table(conn, table_id)
    if table["status"] != "bill":
        return
    left = conn.execute(
        "SELECT id FROM orders WHERE table_id=? AND status='bill'", (table_id,)
    ).fetchall()
    if not left:
        conn.execute(
            "UPDATE tables SET status='busy', bill_at=NULL WHERE id=?", (table_id,)
        )
        conn.execute("DELETE FROM receipts WHERE table_id=? AND paid=0", (table_id,))
        return
    total = _table_bill_total(conn, table_id)
    conn.execute(
        "UPDATE receipts SET total_minor=? WHERE table_id=? AND paid=0",
        (total, table_id),
    )


def cancel_order(user, order_id):
    order_id = as_int(order_id, "not_found")
    messages = []
    with connect() as conn:
        order = _order(conn, order_id)
        if user["role"] == "admin":
            if order["status"] not in ADMIN_CANCEL:
                raise ApiError("cannot_cancel")
        elif user["role"] == "waiter":
            if order["waiter_id"] != user["id"]:
                raise ApiError("not_your_table", 403)
            if order["status"] != "new":
                raise ApiError("cannot_cancel")
        else:
            raise ApiError("forbidden", 403)
        previous = order["status"]
        conn.execute("UPDATE orders SET status='cancelled' WHERE id=?", (order_id,))
        if previous == "bill":
            _refresh_bill(conn, order["table_id"])
        audience = "none"
        recipients = []
        if previous != "new":
            audience = "cooks"
            recipients = _ids(conn, "cook")
        event_id = _event(
            conn,
            "order_cancelled",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": order["waiter_name"],
                "note": order["note"],
                "items": _event_item_payload(conn, order_id),
                "total_minor": _order_total(conn, order_id),
            },
            audience=audience,
            order_id=order_id,
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=order["waiter_id"],
            waiter_name=order["waiter_name"],
            cook_id=order["cook_id"],
        )
        messages = _notify(conn, event_id, recipients)
        result = _order_public(conn, order_id, with_price=user["role"] != "cook")
    deliver(messages)
    return result


def take_table(user, table_id):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    table_id = as_int(table_id, "not_found")
    with connect() as conn:
        table = _table(conn, table_id)
        if table["status"] == "free":
            conn.execute(
                "UPDATE tables SET status='busy', waiter_id=?, bill_at=NULL WHERE id=?",
                (user["id"], table_id),
            )
            _event(
                conn,
                "table_taken",
                user,
                {"table_label": table["label"], "waiter_name": user["name"]},
                table_id=table_id,
                table_label=table["label"],
                waiter_id=user["id"],
                waiter_name=user["name"],
            )
        elif table["waiter_id"] == user["id"]:
            pass
        else:
            raise ApiError("table_taken")
        row = conn.execute("SELECT * FROM tables WHERE id=?", (table_id,)).fetchone()
        return _table_public(conn, row)


def create_order(user, table_id, items, note, notify_cooks=True):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    table_id = as_int(table_id, "need_table")
    note = clean_text(note or "", 300, "note_long", "note_long", required=False)
    if not isinstance(items, list):
        raise ApiError("bad_json")
    merged = {}
    for raw in items:
        if not isinstance(raw, dict):
            raise ApiError("bad_json")
        dish_id = as_int(raw.get("dish_id"), "no_such_dish")
        qty = as_int(raw.get("qty"), "bad_qty")
        if qty == 0:
            continue
        if qty < 1 or qty > 99:
            raise ApiError("bad_qty")
        merged[dish_id] = merged.get(dish_id, 0) + qty
        if merged[dish_id] > 99:
            raise ApiError("bad_qty")
    if not merged:
        raise ApiError("need_items")
    if len(merged) > 40:
        raise ApiError("too_many_items")
    messages = []
    with connect() as conn:
        table = _table(conn, table_id)
        if table["waiter_id"] != user["id"]:
            raise ApiError("not_your_table", 403)
        if table["status"] == "bill":
            raise ApiError("table_at_bill")
        if table["status"] != "busy":
            raise ApiError("need_table")
        dishes = []
        for dish_id, qty in merged.items():
            dish = conn.execute("SELECT * FROM dishes WHERE id=?", (dish_id,)).fetchone()
            if not dish:
                raise ApiError("no_such_dish")
            if not dish["active"]:
                raise ApiError("dish_inactive")
            dishes.append((dish, qty))
        order_id = _next(conn, "order")
        conn.execute(
            """
            INSERT INTO orders(
              id, table_id, table_label, waiter_id, waiter_name, cook_name, status, note, created_at
            ) VALUES (?,?,?,?,?,'','new',?,?)
            """,
            (order_id, table_id, table["label"], user["id"], user["name"], note, i18n.now_iso()),
        )
        for dish, qty in dishes:
            conn.execute(
                """
                INSERT INTO order_items(
                  order_id, dish_id, name_tg, name_ru, name_en, qty, price_minor
                ) VALUES (?,?,?,?,?,?,?)
                """,
                (
                    order_id,
                    dish["id"],
                    dish["name_tg"],
                    dish["name_ru"],
                    dish["name_en"],
                    qty,
                    dish["price_minor"],
                ),
            )
        cooks = _ids(conn, "cook")
        messages = []
        if notify_cooks:
            event_id = _event(
                conn,
                "order_new",
                user,
                {
                    "table_label": table["label"],
                    "waiter_name": user["name"],
                    "note": note,
                    "items": _event_item_payload(conn, order_id),
                    "total_minor": _order_total(conn, order_id),
                },
                audience="cooks",
                order_id=order_id,
                table_id=table_id,
                table_label=table["label"],
                waiter_id=user["id"],
                waiter_name=user["name"],
            )
            messages = _notify(conn, event_id, cooks)
        result = {
            "order": _order_public(conn, order_id, with_price=True),
            "warning": "" if (not notify_cooks or cooks) else "no_cook",
        }
    deliver(messages)
    return result


def cook_take(user, order_id):
    if user["role"] != "cook":
        raise ApiError("forbidden", 403)
    order_id = as_int(order_id, "not_found")
    with connect() as conn:
        order = _order(conn, order_id)
        if order["status"] != "new":
            raise ApiError("bad_status")
        conn.execute(
            "UPDATE orders SET status='kitchen', cook_id=?, cook_name=? WHERE id=?",
            (user["id"], user["name"], order_id),
        )
        _event(
            conn,
            "order_taken",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": order["waiter_name"],
                "cook_name": user["name"],
                "note": order["note"],
                "items": _event_item_payload(conn, order_id),
            },
            order_id=order_id,
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=order["waiter_id"],
            waiter_name=order["waiter_name"],
            cook_id=user["id"],
        )
        return _order_public(conn, order_id, with_price=False)


def cook_ready(user, order_id):
    if user["role"] != "cook":
        raise ApiError("forbidden", 403)
    order_id = as_int(order_id, "not_found")
    messages = []
    with connect() as conn:
        order = _order(conn, order_id)
        if order["status"] not in ("new", "kitchen"):
            raise ApiError("bad_status")
        cook_id = order["cook_id"] or user["id"]
        cook_name = order["cook_name"] or user["name"]
        conn.execute(
            "UPDATE orders SET status='ready', cook_id=?, cook_name=? WHERE id=?",
            (cook_id, cook_name, order_id),
        )
        event_id = _event(
            conn,
            "order_ready",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": order["waiter_name"],
                "cook_name": cook_name,
                "note": order["note"],
                "items": _event_item_payload(conn, order_id),
            },
            audience="waiter",
            audience_name=order["waiter_name"],
            order_id=order_id,
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=order["waiter_id"],
            waiter_name=order["waiter_name"],
            cook_id=cook_id,
        )
        messages = _notify(conn, event_id, [order["waiter_id"]])
        result = _order_public(conn, order_id, with_price=False)
    deliver(messages)
    return result


def serve_order(user, order_id):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    order_id = as_int(order_id, "not_found")
    with connect() as conn:
        order = _order(conn, order_id)
        if order["waiter_id"] != user["id"]:
            raise ApiError("not_your_table", 403)
        if order["status"] != "ready":
            raise ApiError("bad_status")
        conn.execute("UPDATE orders SET status='served' WHERE id=?", (order_id,))
        _event(
            conn,
            "order_served",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": order["waiter_name"],
                "note": order["note"],
                "items": _event_item_payload(conn, order_id),
            },
            order_id=order_id,
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=order["waiter_id"],
            waiter_name=order["waiter_name"],
            cook_id=order["cook_id"],
        )
        return _order_public(conn, order_id, with_price=True)


def send_bill(user, table_id):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    table_id = as_int(table_id, "not_found")
    messages = []
    with connect() as conn:
        table = _table(conn, table_id)
        if table["waiter_id"] != user["id"]:
            raise ApiError("not_your_table", 403)
        if table["status"] == "bill":
            raise ApiError("table_at_bill")
        if table["status"] != "busy":
            raise ApiError("bad_status")
        orders = conn.execute(
            f"SELECT id FROM orders WHERE table_id=? AND status IN ({','.join('?' for _ in BILL_FROM)})",
            (table_id, *BILL_FROM),
        ).fetchall()
        if not orders:
            raise ApiError("empty_bill")
        conn.execute(
            f"UPDATE orders SET status='bill' WHERE table_id=? AND status IN ({','.join('?' for _ in BILL_FROM)})",
            (table_id, *BILL_FROM),
        )
        now = i18n.now_iso()
        conn.execute(
            "UPDATE tables SET status='bill', bill_at=? WHERE id=?",
            (now, table_id),
        )
        total = _table_bill_total(conn, table_id)
        cashiers = _ids(conn, "cashier")
        event_id = _event(
            conn,
            "table_bill",
            user,
            {
                "table_label": table["label"],
                "waiter_name": user["name"],
                "total_minor": total,
            },
            audience="cashiers",
            table_id=table_id,
            table_label=table["label"],
            waiter_id=user["id"],
            waiter_name=user["name"],
        )
        messages = _notify(conn, event_id, cashiers)
        result = {
            "table_id": table_id,
            "total": somoni(total),
            "warning": "" if cashiers else "no_cashier",
        }
    deliver(messages)
    return result


def _ensure_waiter_table(user, label):
    label = clean_text(label, 40, "label_required", "name_long")
    with connect() as conn:
        row = None
        folded = label.casefold()
        for existing in conn.execute("SELECT * FROM tables").fetchall():
            if existing["label"].casefold() == folded:
                row = existing
                break
        taken = False
        if row is None:
            cur = conn.execute(
                "INSERT INTO tables(label, status, waiter_id, bill_at) VALUES (?, 'busy', ?, NULL)",
                (label, user["id"]),
            )
            table_id = cur.lastrowid
            table_label = label
            taken = True
        else:
            table_id = row["id"]
            table_label = row["label"]
            if row["status"] == "bill":
                raise ApiError("table_at_bill")
            if row["status"] != "free" and row["waiter_id"] not in (None, user["id"]):
                raise ApiError("table_taken")
            if row["status"] == "free" or row["waiter_id"] != user["id"]:
                conn.execute(
                    "UPDATE tables SET status='busy', waiter_id=?, bill_at=NULL WHERE id=?",
                    (user["id"], table_id),
                )
                taken = True
        if taken:
            _event(
                conn,
                "table_taken",
                user,
                {"table_label": table_label, "waiter_name": user["name"]},
                table_id=table_id,
                table_label=table_label,
                waiter_id=user["id"],
                waiter_name=user["name"],
            )
        return table_id


def _open_order_total(conn, table_id):
    row = conn.execute(
        """
        SELECT COALESCE(SUM(oi.qty * oi.price_minor), 0) AS s
        FROM order_items oi
        JOIN orders o ON o.id = oi.order_id
        WHERE o.table_id=? AND o.status NOT IN ('closed','cancelled')
        """,
        (table_id,),
    ).fetchone()
    return int(row["s"] or 0)


def _store_waiter_receipt(user, table_id):
    with connect() as conn:
        table = _table(conn, table_id)
        if table["status"] not in ("busy", "bill"):
            raise ApiError("not_billing")
        total = _table_bill_total(conn, table_id) if table["status"] == "bill" else _open_order_total(conn, table_id)
        waiter_id, waiter_name = _bill_names(conn, table)
        receipt = conn.execute(
            "SELECT * FROM receipts WHERE table_id=? AND paid=0 ORDER BY id DESC LIMIT 1",
            (table_id,),
        ).fetchone()
        if receipt:
            conn.execute(
                """
                UPDATE receipts
                SET total_minor=?, waiter_id=?, waiter_name=?, language=?
                WHERE id=?
                """,
                (total, waiter_id, waiter_name, user["language"], receipt["id"]),
            )
            receipt_id = receipt["id"]
        else:
            receipt_id = _next(conn, "receipt")
            conn.execute(
                """
                INSERT INTO receipts(
                  id, table_id, table_label, waiter_id, waiter_name, cashier_id, cashier_name,
                  total_minor, language, paid, created_at, paid_at, released
                ) VALUES (?,?,?,?,?,NULL,'',?,?,0,?,NULL,0)
                """,
                (
                    receipt_id,
                    table_id,
                    table["label"],
                    waiter_id,
                    waiter_name,
                    total,
                    user["language"],
                    i18n.now_iso(),
                ),
            )
        return _receipt_public(conn, receipt_id)


def place_waiter_check(user, table_label, items, note):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    clean_text(table_label, 40, "label_required", "name_long")
    if not isinstance(items, list) or not any(
        isinstance(raw, dict) and str(raw.get("qty") or "").isdigit() and int(raw.get("qty") or 0) > 0
        for raw in items
    ):
        raise ApiError("need_items")
    table_id = _ensure_waiter_table(user, table_label)
    created = create_order(user, table_id, items, note, notify_cooks=True)
    receipt = _store_waiter_receipt(user, table_id)
    return {"receipt": receipt, "warning": created.get("warning") or ""}


def accept_order(user, order_id):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    order_id = as_int(order_id, "not_found")
    with connect() as conn:
        order = _order(conn, order_id)
        if order["waiter_id"] != user["id"]:
            raise ApiError("not_your_table", 403)
        if order["status"] != "ready":
            raise ApiError("bad_status")
        conn.execute("UPDATE orders SET status='served' WHERE id=?", (order_id,))
        _event(
            conn,
            "order_served",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": order["waiter_name"],
                "note": order["note"],
                "items": _event_item_payload(conn, order_id),
            },
            order_id=order_id,
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=order["waiter_id"],
            waiter_name=order["waiter_name"],
            cook_id=order["cook_id"],
        )
        result = _order_public(conn, order_id, with_price=True)
    return result


def send_order_check(user, order_id):
    if user["role"] != "waiter":
        raise ApiError("forbidden", 403)
    order_id = as_int(order_id, "not_found")
    messages = []
    with connect() as conn:
        order = _order(conn, order_id)
        if order["waiter_id"] != user["id"]:
            raise ApiError("not_your_table", 403)
        if order["status"] != "served":
            raise ApiError("bad_status")
        total = _open_order_total(conn, order["table_id"])
        receipt = conn.execute(
            "SELECT * FROM receipts WHERE table_id=? AND paid=0 ORDER BY id DESC LIMIT 1",
            (order["table_id"],),
        ).fetchone()
        if receipt and int(receipt["released"] or 0) == 1:
            raise ApiError("bad_status")
        if receipt:
            conn.execute(
                "UPDATE receipts SET released=1, total_minor=? WHERE id=?",
                (total, receipt["id"]),
            )
        else:
            receipt_id = _next(conn, "receipt")
            conn.execute(
                """
                INSERT INTO receipts(
                  id, table_id, table_label, waiter_id, waiter_name, cashier_id, cashier_name,
                  total_minor, language, paid, created_at, paid_at, released
                ) VALUES (?,?,?,?,?,NULL,'',?,?,0,?,NULL,1)
                """,
                (
                    receipt_id,
                    order["table_id"],
                    order["table_label"],
                    user["id"],
                    user["name"],
                    total,
                    user["language"],
                    i18n.now_iso(),
                ),
            )
        cashiers = _ids(conn, "cashier")
        event_id = _event(
            conn,
            "table_bill",
            user,
            {
                "table_label": order["table_label"],
                "waiter_name": user["name"],
                "total_minor": total,
            },
            audience="cashiers",
            table_id=order["table_id"],
            table_label=order["table_label"],
            waiter_id=user["id"],
            waiter_name=user["name"],
        )
        messages = _notify(conn, event_id, cashiers)
        result = _order_public(conn, order_id, with_price=True)
    deliver(messages)
    return result


def _bill_names(conn, table):
    order = conn.execute(
        "SELECT waiter_id, waiter_name FROM orders WHERE table_id=? AND status='bill' ORDER BY id LIMIT 1",
        (table["id"],),
    ).fetchone()
    waiter_id = table["waiter_id"] or (order["waiter_id"] if order else None)
    waiter_name = ""
    if waiter_id:
        staff = conn.execute("SELECT name FROM staff WHERE id=?", (waiter_id,)).fetchone()
        waiter_name = staff["name"] if staff else ""
    if not waiter_name and order:
        waiter_name = order["waiter_name"]
    return waiter_id, waiter_name


def open_receipt(user, table_id, language=None):
    if user["role"] != "cashier":
        raise ApiError("forbidden", 403)
    table_id = as_int(table_id, "not_found")
    language = check_lang(language or user["language"])
    with connect() as conn:
        table = _table(conn, table_id)
        if table["status"] not in ("busy", "bill"):
            raise ApiError("not_billing")
        orders = conn.execute(
            "SELECT id FROM orders WHERE table_id=? AND status NOT IN ('closed','cancelled')",
            (table_id,),
        ).fetchall()
        if not orders:
            raise ApiError("empty_bill")
        total = _table_bill_total(conn, table_id) if table["status"] == "bill" else _open_order_total(conn, table_id)
        waiter_id, waiter_name = _bill_names(conn, table)
        receipt = conn.execute(
            "SELECT * FROM receipts WHERE table_id=? AND paid=0 ORDER BY id DESC LIMIT 1",
            (table_id,),
        ).fetchone()
        if receipt:
            conn.execute(
                """
                UPDATE receipts
                SET language=?, total_minor=?, cashier_id=?, cashier_name=?, waiter_id=?, waiter_name=?
                WHERE id=?
                """,
                (language, total, user["id"], user["name"], waiter_id, waiter_name, receipt["id"]),
            )
            receipt_id = receipt["id"]
            created = False
        else:
            receipt_id = _next(conn, "receipt")
            conn.execute(
                """
                INSERT INTO receipts(
                  id, table_id, table_label, waiter_id, waiter_name, cashier_id, cashier_name,
                  total_minor, language, paid, created_at, paid_at
                ) VALUES (?,?,?,?,?,?,?,?,?,0,?,NULL)
                """,
                (
                    receipt_id,
                    table_id,
                    table["label"],
                    waiter_id,
                    waiter_name,
                    user["id"],
                    user["name"],
                    total,
                    language,
                    i18n.now_iso(),
                ),
            )
            created = True
        if created:
            _event(
                conn,
                "receipt_shown",
                user,
                {
                    "table_label": table["label"],
                    "waiter_name": waiter_name,
                    "cashier_name": user["name"],
                    "total_minor": total,
                    "receipt_id": receipt_id,
                },
                table_id=table_id,
                table_label=table["label"],
                receipt_id=receipt_id,
                waiter_id=waiter_id,
                waiter_name=waiter_name,
                cashier_id=user["id"],
            )
        return _receipt_public(conn, receipt_id)


def set_receipt_language(user, receipt_id, language):
    if user["role"] not in ("cashier", "admin"):
        raise ApiError("forbidden", 403)
    receipt_id = as_int(receipt_id, "not_found")
    language = check_lang(language)
    with connect() as conn:
        row = conn.execute("SELECT id FROM receipts WHERE id=?", (receipt_id,)).fetchone()
        if not row:
            raise ApiError("not_found", 404)
        conn.execute("UPDATE receipts SET language=? WHERE id=?", (language, receipt_id))
        return _receipt_public(conn, receipt_id)


def pay_table(user, table_id):
    if user["role"] != "cashier":
        raise ApiError("forbidden", 403)
    table_id = as_int(table_id, "not_found")
    messages = []
    with connect() as conn:
        table = _table(conn, table_id)
        if table["status"] == "free":
            raise ApiError("already_paid", 409)
        if table["status"] not in ("busy", "bill"):
            raise ApiError("not_billing")
        orders = conn.execute(
            "SELECT id FROM orders WHERE table_id=? AND status NOT IN ('closed','cancelled')",
            (table_id,),
        ).fetchall()
        if not orders:
            raise ApiError("empty_bill")
        total = _table_bill_total(conn, table_id) if table["status"] == "bill" else _open_order_total(conn, table_id)
        waiter_id, waiter_name = _bill_names(conn, table)
        now = i18n.now_iso()
        receipt = conn.execute(
            "SELECT * FROM receipts WHERE table_id=? AND paid=0 ORDER BY id DESC LIMIT 1",
            (table_id,),
        ).fetchone()
        if receipt:
            conn.execute(
                """
                UPDATE receipts
                SET cashier_id=?, cashier_name=?, total_minor=?, paid=1, paid_at=?, waiter_id=?, waiter_name=?
                WHERE id=?
                """,
                (user["id"], user["name"], total, now, waiter_id, waiter_name, receipt["id"]),
            )
            receipt_id = receipt["id"]
        else:
            receipt_id = _next(conn, "receipt")
            conn.execute(
                """
                INSERT INTO receipts(
                  id, table_id, table_label, waiter_id, waiter_name, cashier_id, cashier_name,
                  total_minor, language, paid, created_at, paid_at
                ) VALUES (?,?,?,?,?,?,?,?,?,1,?,?)
                """,
                (
                    receipt_id,
                    table_id,
                    table["label"],
                    waiter_id,
                    waiter_name,
                    user["id"],
                    user["name"],
                    total,
                    user["language"],
                    now,
                    now,
                ),
            )
        conn.execute(
            "UPDATE orders SET status='closed' WHERE table_id=? AND status NOT IN ('closed','cancelled')",
            (table_id,),
        )
        conn.execute(
            "UPDATE tables SET status='free', waiter_id=NULL, bill_at=NULL WHERE id=?",
            (table_id,),
        )
        event_id = _event(
            conn,
            "payment",
            user,
            {
                "table_label": table["label"],
                "waiter_name": waiter_name,
                "cashier_name": user["name"],
                "total_minor": total,
                "receipt_id": receipt_id,
            },
            audience="waiter",
            audience_name=waiter_name,
            table_id=table_id,
            table_label=table["label"],
            receipt_id=receipt_id,
            waiter_id=waiter_id,
            waiter_name=waiter_name,
            cashier_id=user["id"],
        )
        messages = _notify(conn, event_id, [waiter_id] if waiter_id else [])
        result = _receipt_public(conn, receipt_id)
    deliver(messages)
    return result


def _table_open_total(conn, table_id, waiter_id):
    row = conn.execute(
        """
        SELECT COALESCE(SUM(oi.qty * oi.price_minor), 0) AS s
        FROM order_items oi
        JOIN orders o ON o.id = oi.order_id
        WHERE o.table_id=? AND o.waiter_id=? AND o.status NOT IN ('closed','cancelled')
        """,
        (table_id, waiter_id),
    ).fetchone()
    return int(row["s"] or 0)


def work(user):
    with connect() as conn:
        unread = _unread(conn, user["id"]) if user["kind"] == "staff" else 0
        if user["role"] == "waiter":
            home = _waiter_home(conn, user)
        elif user["role"] == "cook":
            home = _cook_home(conn, user)
        elif user["role"] == "cashier":
            home = _cashier_home(conn)
        else:
            raise ApiError("forbidden", 403)
        home["unread"] = unread
        return home


def _waiter_home(conn, user):
    tables = conn.execute(
        "SELECT * FROM tables WHERE status='free' OR waiter_id=?",
        (user["id"],),
    ).fetchall()
    tables = sorted(tables, key=lambda row: label_key(row["label"]))
    table_rows = []
    for row in tables:
        item = _table_public(conn, row)
        if row["waiter_id"] == user["id"]:
            item["total"] = somoni(_table_open_total(conn, row["id"], user["id"]))
            item["mine"] = True
        else:
            item["mine"] = False
            item["waiter_name"] = ""
        table_rows.append(item)
    orders = conn.execute(
        """
        SELECT id FROM orders
        WHERE waiter_id=? AND status NOT IN ('closed','cancelled')
        ORDER BY id DESC
        """,
        (user["id"],),
    ).fetchall()
    pending = {
        row["table_id"]
        for row in conn.execute(
            "SELECT table_id FROM receipts WHERE waiter_id=? AND paid=0 AND released=0",
            (user["id"],),
        )
    }
    order_rows = []
    for row in orders:
        item = _order_public(conn, row["id"], with_price=True)
        item["can_send"] = item["status"] == "served" and item["table_id"] in pending
        order_rows.append(item)
    receipts = conn.execute(
        "SELECT id FROM receipts WHERE waiter_id=? ORDER BY id DESC LIMIT 40",
        (user["id"],),
    ).fetchall()
    return {
        "tables": table_rows,
        "orders": order_rows,
        "receipts": [_receipt_public(conn, row["id"]) for row in receipts],
    }


def _cook_home(conn, user):
    rows = conn.execute(
        """
        SELECT id FROM orders
        WHERE status IN ('new','kitchen')
        ORDER BY CASE status WHEN 'new' THEN 0 ELSE 1 END, created_at, id
        """
    ).fetchall()
    purchases, total = _expense_rows(conn, user["id"])
    return {
        "orders": [_order_public(conn, row["id"], with_price=False) for row in rows],
        "expenses": purchases,
        "expense_total": total,
    }


def _cashier_home(conn):
    rows = conn.execute(
        """
        SELECT DISTINCT t.* FROM tables t
        LEFT JOIN receipts r ON r.table_id=t.id AND r.paid=0 AND r.released=1
        WHERE t.status='bill' OR (t.status='busy' AND r.id IS NOT NULL)
        """
    ).fetchall()
    tables = []
    for row in rows:
        _, waiter_name = _bill_names(conn, row)
        total = _table_bill_total(conn, row["id"]) if row["status"] == "bill" else _open_order_total(conn, row["id"])
        tables.append(
            {
                "id": row["id"],
                "label": row["label"],
                "waiter_name": waiter_name,
                "total": somoni(total),
                "bill_at": row["bill_at"] or "",
            }
        )
    tables.sort(key=lambda item: (item["bill_at"], label_key(item["label"])))
    expenses, total = _expense_rows(conn, None)
    return {"tables": tables, "expenses": expenses, "expense_total": total}


def _expense_rows(conn, staff_id):
    if staff_id is None:
        rows = conn.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT 80").fetchall()
        total = conn.execute("SELECT COALESCE(SUM(amount_minor), 0) AS s FROM expenses").fetchone()["s"]
    else:
        rows = conn.execute(
            "SELECT * FROM expenses WHERE staff_id=? AND kind='purchase' ORDER BY id DESC LIMIT 50",
            (staff_id,),
        ).fetchall()
        total = conn.execute(
            "SELECT COALESCE(SUM(amount_minor), 0) AS s FROM expenses WHERE staff_id=? AND kind='purchase'",
            (staff_id,),
        ).fetchone()["s"]
    items = []
    for row in rows:
        items.append({
            "id": row["id"],
            "kind": row["kind"],
            "title": row["title"],
            "amount": somoni(row["amount_minor"]),
            "staff_name": row["staff_name"],
            "time_text": i18n.fmt_dt(row["created_at"]),
        })
    return items, somoni(int(total or 0))


def add_expense(user, title, amount, kind):
    if kind == "purchase" and user["role"] != "cook":
        raise ApiError("forbidden", 403)
    if kind == "expense" and user["role"] != "cashier":
        raise ApiError("forbidden", 403)
    if kind not in ("purchase", "expense"):
        raise ApiError("forbidden", 403)
    title = clean_text(title, 80, "name_required", "name_long")
    amount_minor = parse_minor(amount, "amount_invalid", positive=True)
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO expenses(kind, title, amount_minor, staff_id, staff_name, created_at)
            VALUES (?,?,?,?,?,?)
            """,
            (kind, title, amount_minor, user["id"], user["name"], i18n.now_iso()),
        )
    return {"ok": True}


def waiter_menu():
    return [dish for dish in list_dishes() if dish["active"]]


def list_notifications(user):
    if user["kind"] != "staff":
        return []
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT n.id, n.created_at, n.read_at, e.payload
            FROM notifications n
            JOIN events e ON e.id = n.event_id
            WHERE n.staff_id=?
            ORDER BY n.id DESC
            LIMIT 100
            """,
            (user["id"],),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "time_text": i18n.fmt_dt(row["created_at"]),
                "text": i18n.render_event(json.loads(row["payload"]), user["language"]),
                "read": row["read_at"] is not None,
            }
            for row in rows
        ]


def mark_notifications_read(user):
    if user["kind"] != "staff":
        return
    with connect() as conn:
        conn.execute(
            "UPDATE notifications SET read_at=? WHERE staff_id=? AND read_at IS NULL",
            (i18n.now_iso(), user["id"]),
        )


def _table_query_match(label, query, lang):
    query = (query or "").strip()
    if not query:
        return True
    label = (label or "").strip()
    hay = f"{label.casefold()} {i18n.format_table(label, lang).casefold()}"
    if query.isdigit():
        return re.search(rf"(?<!\d){re.escape(query)}(?!\d)", hay) is not None
    return query.casefold() in hay


def list_events(lang, date, role="", waiter_id=None, table=""):
    start, end = day_range(date or i18n.today_str())
    with connect() as conn:
        sql = "SELECT * FROM events WHERE created_at>=? AND created_at<?"
        args = [start, end]
        if role:
            if role not in ("admin", *ROLES):
                raise ApiError("role_invalid")
            sql += " AND actor_role=?"
            args.append(role)
        if waiter_id:
            sql += " AND waiter_id=?"
            args.append(as_int(waiter_id, "bad_json"))
        sql += " ORDER BY id DESC LIMIT 500"
        rows = conn.execute(sql, args).fetchall()
        waiters = conn.execute(
            "SELECT id, name FROM staff WHERE role='waiter' ORDER BY name"
        ).fetchall()
        messages = []
        for row in rows:
            if table and not _table_query_match(row["table_label"], table, lang):
                continue
            messages.append(_event_view(row, lang))
        return {
            "messages": messages,
            "waiters": [{"id": row["id"], "name": row["name"]} for row in waiters],
            "today": i18n.today_str(),
        }


def _event_view(row, lang):
    payload = json.loads(row["payload"])
    return {
        "id": row["id"],
        "type": row["type"],
        "time_text": i18n.fmt_dt(row["created_at"]),
        "actor_name": row["actor_name"] or "",
        "actor_role": row["actor_role"] or "",
        "actor_role_text": i18n.role_label(row["actor_role"], lang) if row["actor_role"] else "",
        "to_text": i18n.audience_text(payload, lang),
        "table_label": row["table_label"] or "",
        "order_id": row["order_id"],
        "text": i18n.render_event(payload, lang),
    }


def _items_text(items, lang):
    parts = []
    for item in items:
        parts.append(
            f"{item['qty']} × {i18n.pick_name(item, lang)} — {i18n.money(item['qty'] * item['price_minor'], lang)}"
        )
    return ", ".join(parts)


def _group_state(statuses):
    live = [status for status in statuses if status != "cancelled"]
    if not live:
        return "overview_cancel"
    if all(status == "closed" for status in live):
        return "overview_paid"
    if any(status == "bill" for status in live) and all(status in ("bill", "closed") for status in live):
        return "overview_bill"
    return "overview_open"


def overview(lang, date, query=""):
    start, end = day_range(date or i18n.today_str())
    needle = (query or "").strip()
    with connect() as conn:
        orders = conn.execute(
            "SELECT * FROM orders WHERE created_at>=? AND created_at<? ORDER BY id",
            (start, end),
        ).fetchall()
        built = []
        for order in orders:
            items = [dict(row) for row in _item_rows(conn, order["id"])]
            if needle and not _order_matches(order, needle, lang):
                continue
            built.append((order, items))
        receipts = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM receipts WHERE created_at>=? AND created_at<? ORDER BY id DESC",
                (start, end),
            ).fetchall()
        ]
        if needle.isdigit():
            extra = conn.execute("SELECT * FROM receipts WHERE id=?", (int(needle),)).fetchone()
            if extra and all(row["id"] != extra["id"] for row in receipts):
                receipts.append(dict(extra))
        receipt_views = []
        for row in receipts:
            if needle and not _receipt_matches(row, needle, lang):
                continue
            receipt_views.append(_receipt_public(conn, row["id"]))
        waiters = {}
        tables = {}
        for order, items in built:
            bucket = waiters.setdefault(
                order["waiter_id"],
                {"id": order["waiter_id"], "name": order["waiter_name"], "orders": []},
            )
            total_minor = sum(item["qty"] * item["price_minor"] for item in items)
            bucket["orders"].append(
                {
                    "id": order["id"],
                    "table_label": order["table_label"],
                    "status": order["status"],
                    "status_text": i18n.status_label(order["status"], lang),
                    "note": order["note"],
                    "time_text": i18n.fmt_dt(order["created_at"]),
                    "items_text": _items_text(items, lang),
                    "total": somoni(total_minor),
                    "can_cancel": order["status"] in ADMIN_CANCEL,
                }
            )
            key = (order["table_label"], order["waiter_id"])
            group = tables.setdefault(
                key,
                {
                    "label": order["table_label"],
                    "waiter_name": order["waiter_name"],
                    "orders": [],
                },
            )
            group["orders"].append((order, items, total_minor))
        waiter_cards = []
        for bucket in waiters.values():
            counted = [order for order in bucket["orders"] if order["status"] != "cancelled"]
            tables_n = {order["table_label"] for order in counted}
            waiter_cards.append(
                {
                    "id": bucket["id"],
                    "name": bucket["name"],
                    "orders_count": len(counted),
                    "tables_count": len(tables_n),
                    "total": round(sum(order["total"] for order in counted), 2),
                    "orders": bucket["orders"],
                }
            )
        waiter_cards.sort(key=lambda card: card["name"].casefold())
        table_cards = []
        for group in tables.values():
            statuses = [order["status"] for order, _, _ in group["orders"]]
            live_items = []
            total_minor = 0
            notes = []
            for order, items, line_total in group["orders"]:
                if order["status"] == "cancelled":
                    continue
                live_items.extend(items)
                total_minor += line_total
                if order["note"]:
                    notes.append(order["note"])
            state_key = _group_state(statuses)
            table_cards.append(
                {
                    "label": group["label"],
                    "waiter_name": group["waiter_name"],
                    "items_text": _items_text(live_items, lang),
                    "note": "; ".join(notes),
                    "total": somoni(total_minor),
                    "state": state_key,
                    "state_text": i18n.t(lang, state_key),
                }
            )
        table_cards.sort(key=lambda card: label_key(card["label"]))
        return {
            "date": date or i18n.today_str(),
            "waiters": waiter_cards,
            "tables": table_cards,
            "receipts": receipt_views,
            "today": i18n.today_str(),
        }


def _order_matches(order, needle, lang):
    folded = needle.casefold()
    if folded in (order["waiter_name"] or "").casefold():
        return True
    if _table_query_match(order["table_label"], needle, lang):
        return True
    if str(order["id"]) == needle.strip():
        return True
    return False


def _receipt_matches(row, needle, lang):
    folded = needle.casefold()
    if str(row["id"]) == needle.strip():
        return True
    if folded in (row["waiter_name"] or "").casefold():
        return True
    if folded in (row["cashier_name"] or "").casefold():
        return True
    return _table_query_match(row["table_label"], needle, lang)
