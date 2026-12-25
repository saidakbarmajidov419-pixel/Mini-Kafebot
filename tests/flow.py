"""Acceptance flow for the cafe Mini App."""

import json
import os
import pathlib
import sys
import tempfile
import threading
from urllib import error, request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["CAFE_DB"] = str(pathlib.Path(tempfile.mkdtemp()) / "cafe.db")
os.environ["ADMIN_LOGIN"] = "admin"
os.environ["ADMIN_PASSWORD"] = "secret12"
os.environ["BOT_TOKEN"] = ""
os.environ["APP_ENV"] = "development"
os.environ["MEDIA_STORAGE"] = "local"
os.environ["MEDIA_DIR"] = str(pathlib.Path(tempfile.mkdtemp()) / "dishes")
os.environ.pop("DATABASE_URL", None)

import server  # noqa: E402

server.prepare()
httpd = server.make_server("127.0.0.1", 0)
PORT = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"


def req(method, path, body=None, token=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    call = request.Request(BASE + path, data=data, method=method)
    call.add_header("Content-Type", "application/json")
    if token:
        call.add_header("Authorization", "Bearer " + token)
    try:
        with request.urlopen(call) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw) if raw else {}


def expect(status, path_status, payload, what):
    if path_status != status:
        raise SystemExit(f"{what}: expected {status}, got {path_status} {payload}")
    return payload


def no_price(obj, where, ban_items=False):
    banned = {"items", "dishes", "menu", "salary"}
    if isinstance(obj, dict):
        for key, value in obj.items():
            if "price" in key or (ban_items and key in banned):
                raise SystemExit(f"{where} leaked {key}")
            no_price(value, where, ban_items)
    elif isinstance(obj, list):
        for value in obj:
            no_price(value, where, ban_items)


def main():
    status, payload = req("POST", "/api/login/admin", {"login": "admin", "password": "wrong", "language": "tg"})
    expect(401, status, payload, "wrong password")
    if payload.get("error") != "bad_login":
        raise SystemExit(payload)

    status, admin = req("POST", "/api/login/admin", {"login": "admin", "password": "secret12", "language": "tg"})
    expect(200, status, admin, "admin login")
    token = admin["token"]

    with request.urlopen(BASE + "/") as resp:
        html = resp.read().decode("utf-8")
    if 'id="app"' not in html:
        raise SystemExit("index missing app")

    def staff(name, role, salary):
        status, row = req("POST", "/api/admin/staff", {"name": name, "role": role, "salary": salary}, token)
        expect(200, status, row, "create " + name)
        if "password" in json.dumps(row):
            raise SystemExit("staff password field")
        return row

    ali = staff("Али", "waiter", 1000)
    cook = staff("Сироҷ", "cook", 1200)
    cashier = staff("Зуҳро", "cashier", 1100)
    extra = staff("Мувваққат", "waiter", 1)
    beh = staff("Беҳруз", "waiter", 900)
    status, dup = req("POST", "/api/admin/staff", {"name": "али", "role": "cook", "salary": 1}, token)
    expect(400, status, dup, "duplicate name")

    status, people = req("GET", "/api/admin/staff", token=token)
    expect(200, status, people, "staff list")
    if "password" in json.dumps(people):
        raise SystemExit("password leaked in staff list")

    status, off = req("PATCH", f"/api/admin/staff/{extra['id']}", {
        "name": "Мувваққат", "role": "waiter", "salary": 1, "active": False,
    }, token)
    expect(200, status, off, "deactivate")
    status, options = req("GET", "/api/staff/options")
    expect(200, status, options, "options")
    names = [row["name"] for row in options]
    if "Мувваққат" in names or "password" in json.dumps(options):
        raise SystemExit(options)
    status, hidden = req("POST", "/api/login/staff", {"staff_id": extra["id"], "language": "tg"})
    expect(404, status, hidden, "inactive login")

    def dish(body):
        status, row = req("POST", "/api/admin/dishes", body, token)
        expect(200, status, row, "dish")
        return row

    shorbo = dish({
        "name_tg": "Шӯрбо", "name_ru": "Суп", "name_en": "Soup",
        "section_tg": "Хӯрок", "section_ru": "Еда", "section_en": "Food",
        "price": 40, "active": True,
    })
    choy = dish({
        "name_tg": "Чой", "name_ru": "", "name_en": "",
        "section_tg": "Нӯшокӣ", "price": 6, "active": True,
    })
    water = dish({"name_tg": "Об", "section_tg": "Нӯшокӣ", "price": 2, "active": False})
    status, table = req("POST", "/api/admin/tables", {"label": "5"}, token)
    expect(200, status, table, "table")
    status, table6 = req("POST", "/api/admin/tables", {"label": "6"}, token)
    expect(200, status, table6, "table 6")

    status, me = req("POST", "/api/language", {"language": "ru"}, token)
    expect(200, status, me, "admin ru")
    if me["language"] != "ru":
        raise SystemExit(me)
    status, me = req("POST", "/api/language", {"language": "tg"}, token)
    expect(200, status, me, "admin tg")

    status, ali_login = req("POST", "/api/login/staff", {"staff_id": ali["id"], "language": "tg"})
    expect(200, status, ali_login, "ali")
    ali_token = ali_login["token"]
    status, cook_login = req("POST", "/api/login/staff", {"staff_id": cook["id"], "language": "tg"})
    cook_token = expect(200, status, cook_login, "cook")["token"]
    status, cash_login = req("POST", "/api/login/staff", {"staff_id": cashier["id"], "language": "ru"})
    cash_token = expect(200, status, cash_login, "cashier")["token"]
    status, beh_login = req("POST", "/api/login/staff", {"staff_id": beh["id"], "language": "tg"})
    beh_token = expect(200, status, beh_login, "beh")["token"]

    status, forbidden = req("GET", "/api/admin/staff", token=ali_token)
    expect(403, status, forbidden, "waiter admin")
    status, menu = req("GET", "/api/waiter/menu", token=ali_token)
    expect(200, status, menu, "menu")
    if any(row["name_tg"] == "Об" for row in menu):
        raise SystemExit("inactive dish in menu")

    status, taken = req("POST", f"/api/waiter/tables/{table['id']}/take", {}, ali_token)
    expect(200, status, taken, "take")
    status, blocked = req("POST", f"/api/waiter/tables/{table['id']}/take", {}, beh_token)
    expect(400, status, blocked, "other waiter")
    if blocked.get("error") != "table_taken":
        raise SystemExit(blocked)

    status, empty = req("POST", "/api/waiter/orders", {"table_id": table["id"], "items": [], "note": ""}, ali_token)
    expect(400, status, empty, "empty order")
    status, bad_dish = req("POST", "/api/waiter/orders", {
        "table_id": table["id"], "items": [{"dish_id": water["id"], "qty": 1}], "note": "",
    }, ali_token)
    expect(400, status, bad_dish, "inactive order")

    status, created = req("POST", "/api/waiter/orders", {
        "table_id": table["id"],
        "note": "бе пиёз",
        "items": [{"dish_id": shorbo["id"], "qty": 2}, {"dish_id": choy["id"], "qty": 1}],
    }, ali_token)
    expect(200, status, created, "order")
    order = created["order"]
    if order["id"] != 1001 or order["total"] != 86:
        raise SystemExit(order)

    status, changed = req("PATCH", f"/api/admin/dishes/{shorbo['id']}", {
        "name_tg": "Шӯрбо", "name_ru": "Суп", "name_en": "Soup",
        "section_tg": "Хӯрок", "section_ru": "Еда", "section_en": "Food",
        "price": 1, "active": True,
    }, token)
    expect(200, status, changed, "price change")
    status, work = req("GET", "/api/work", token=ali_token)
    expect(200, status, work, "waiter work")
    if work["orders"][0]["total"] != 86:
        raise SystemExit("price snapshot failed")
    req("PATCH", f"/api/admin/dishes/{shorbo['id']}", {
        "name_tg": "Шӯрбо", "name_ru": "Суп", "name_en": "Soup",
        "section_tg": "Хӯрок", "price": 40, "active": True,
    }, token)

    status, notes = req("GET", "/api/notifications", token=cook_token)
    expect(200, status, notes, "cook notes")
    text = next(row["text"] for row in notes if row["text"].startswith("Закази нав"))
    expected = "Закази нав №1001. Стол 5. Пешхизмат: Али.\n2 × Шӯрбо, 1 × Чой. Эзоҳ: бе пиёз."
    if text != expected:
        raise SystemExit(repr(text))

    status, kitchen = req("GET", "/api/work", token=cook_token)
    expect(200, status, kitchen, "kitchen")
    no_price(kitchen, "cook")
    status, took = req("POST", f"/api/cook/orders/{order['id']}/take", {}, cook_token)
    expect(200, status, took, "cook take")
    status, early = req("POST", f"/api/waiter/orders/{order['id']}/cancel", {}, ali_token)
    expect(400, status, early, "waiter cancel after kitchen")
    status, ready = req("POST", f"/api/cook/orders/{order['id']}/ready", {}, cook_token)
    expect(200, status, ready, "ready")
    status, ali_notes = req("GET", "/api/notifications", token=ali_token)
    ready_text = next(row["text"] for row in ali_notes if "омода" in row["text"])
    if ready_text != "Закази №1001 омода аст. Стол 5. Метавонед баред.":
        raise SystemExit(repr(ready_text))
    status, served = req("POST", f"/api/waiter/orders/{order['id']}/served", {}, ali_token)
    expect(200, status, served, "served")
    status, billed = req("POST", f"/api/waiter/tables/{table['id']}/bill", {}, ali_token)
    expect(200, status, billed, "bill")
    if billed["total"] != 86:
        raise SystemExit(billed)

    status, cash_notes = req("GET", "/api/notifications", token=cash_token)
    bill_text = next(row["text"] for row in cash_notes if "расчёт" in row["text"])
    if bill_text != "Стол 5 к расчёту. Официант: Али. Итого: 86 сомони.":
        raise SystemExit(repr(bill_text))
    status, cash_work = req("GET", "/api/work", token=cash_token)
    expect(200, status, cash_work, "cashier work")
    no_price(cash_work, "cashier", ban_items=True)
    if cash_work["tables"][0]["total"] != 86 or cash_work["tables"][0]["waiter_name"] != "Али":
        raise SystemExit(cash_work)

    status, receipt = req("POST", f"/api/cashier/tables/{table['id']}/receipt", {"language": "en"}, cash_token)
    expect(200, status, receipt, "receipt")
    if "items" in receipt or "price" in receipt or receipt["total"] != 86:
        raise SystemExit(receipt)
    if receipt["cafe_name"] != "Cafe" or not str(receipt["id"]):
        raise SystemExit(receipt)
    status, paid = req("POST", f"/api/cashier/tables/{table['id']}/pay", {}, cash_token)
    expect(200, status, paid, "pay")
    if not paid["paid"] or paid["total"] != 86 or paid["cashier_name"] != "Зуҳро":
        raise SystemExit(paid)
    status, again = req("POST", f"/api/cashier/tables/{table['id']}/pay", {}, cash_token)
    expect(409, status, again, "second pay")
    if again.get("error") != "already_paid":
        raise SystemExit(again)

    status, freed = req("POST", f"/api/waiter/tables/{table['id']}/take", {}, beh_token)
    expect(200, status, freed, "table free after pay")

    status, messages = req("GET", "/api/admin/messages?date=" + req("GET", "/api/cafe")[1]["today"], token=token)
    expect(200, status, messages, "messages")
    blob = "\n".join(row["text"] for row in messages["messages"])
    if "Закази нав №1001" not in blob or "Пул гирифта шуд" not in blob:
        raise SystemExit(blob)
    status, ru = req("POST", "/api/language", {"language": "ru"}, token)
    expect(200, status, ru, "switch ru")
    status, ru_feed = req("GET", "/api/admin/messages?date=" + ru_messages_date(), token=token)
    ru_blob = "\n".join(row["text"] for row in ru_feed["messages"])
    if "Новый заказ №1001" not in ru_blob:
        raise SystemExit(ru_blob)
    req("POST", "/api/language", {"language": "tg"}, token)

    today = req("GET", "/api/cafe")[1]["today"]
    status, view = req("GET", "/api/admin/overview?date=" + today, token=token)
    expect(200, status, view, "overview")
    ali_card = next(row for row in view["waiters"] if row["name"] == "Али")
    if ali_card["orders_count"] < 1 or abs(ali_card["total"] - 86) > 0.001:
        raise SystemExit(ali_card)
    if not any(row["id"] == paid["id"] for row in view["receipts"]):
        raise SystemExit(view["receipts"])

    status, pay = req("POST", "/api/admin/salary", {
        "staff_id": ali["id"], "pay_date": today, "amount": 1000, "note": "моҳ",
    }, token)
    expect(200, status, pay, "salary")
    status, edited = req("PATCH", f"/api/admin/salary/{pay['id']}", {
        "staff_id": ali["id"], "pay_date": today, "amount": 1100, "note": "моҳ",
    }, token)
    expect(200, status, edited, "salary edit")
    if edited["amount"] != 1100:
        raise SystemExit(edited)
    status, feed = req("GET", "/api/admin/messages?date=" + today, token=token)
    salary_blob = "\n".join(row["text"] for row in feed["messages"])
    if "Маош сабт шуд" not in salary_blob or "Маош ислоҳ шуд" not in salary_blob:
        raise SystemExit(salary_blob)

    status, taken6 = req("POST", f"/api/waiter/tables/{table6['id']}/take", {}, ali_token)
    expect(200, status, taken6, "take 6")
    status, small = req("POST", "/api/waiter/orders", {
        "table_id": table6["id"], "note": "", "items": [{"dish_id": choy["id"], "qty": 1}],
    }, ali_token)
    small_id = expect(200, status, small, "small")["order"]["id"]
    status, cancelled = req("POST", f"/api/waiter/orders/{small_id}/cancel", {}, ali_token)
    expect(200, status, cancelled, "cancel new")
    status, second = req("POST", "/api/waiter/orders", {
        "table_id": table6["id"], "note": "бе пиёз", "items": [{"dish_id": shorbo["id"], "qty": 1}],
    }, ali_token)
    second_id = expect(200, status, second, "second")["order"]["id"]
    req("POST", f"/api/cook/orders/{second_id}/take", {}, cook_token)
    status, denied = req("POST", f"/api/waiter/orders/{second_id}/cancel", {}, ali_token)
    expect(400, status, denied, "waiter cannot cancel kitchen")
    status, admin_cancel = req("POST", f"/api/admin/orders/{second_id}/cancel", {}, token)
    expect(200, status, admin_cancel, "admin cancel")
    status, cook_notes = req("GET", "/api/notifications", token=cook_token)
    if not any("бекор" in row["text"] for row in cook_notes):
        raise SystemExit(cook_notes)

    req("POST", "/api/language", {"language": "ru"}, cook_token)
    status, ru_order = req("POST", "/api/waiter/orders", {
        "table_id": table6["id"], "note": "бе пиёз",
        "items": [{"dish_id": shorbo["id"], "qty": 2}, {"dish_id": choy["id"], "qty": 1}],
    }, ali_token)
    expect(200, status, ru_order, "ru order")
    status, ru_notes = req("GET", "/api/notifications", token=cook_token)
    ru_text = next(row["text"] for row in ru_notes if row["text"].startswith("Новый заказ"))
    if "2 × Суп, 1 × Чой" not in ru_text or "бе пиёз" not in ru_text:
        raise SystemExit(repr(ru_text))

    status, pwd = req("POST", "/api/admin/password", {
        "old_password": "secret12", "new_password": "secret13",
    }, token)
    expect(200, status, pwd, "password")
    status, bad = req("POST", "/api/login/admin", {"login": "admin", "password": "secret12"})
    expect(401, status, bad, "old password dead")
    status, ok = req("POST", "/api/login/admin", {"login": "admin", "password": "secret13"})
    expect(200, status, ok, "new password")
    print("OK")


def ru_messages_date():
    return req("GET", "/api/cafe")[1]["today"]


if __name__ == "__main__":
    try:
        main()
    finally:
        httpd.shutdown()
        httpd.server_close()
