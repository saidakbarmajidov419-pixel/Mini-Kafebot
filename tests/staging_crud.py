"""Synthetic CRUD checks against Neon staging. No real cafe data."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from neon_guard import load_env, require_staging


def connect():
    import psycopg
    from psycopg.rows import dict_row

    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=15)


def main():
    load_env(ROOT / ".env.staging", override=True)
    require_staging("crud")
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM expenses WHERE title LIKE 'TEST %'")
            cur.execute("DELETE FROM receipts WHERE table_label LIKE 'TEST %'")
            cur.execute("DELETE FROM order_items WHERE name_tg LIKE 'TEST %'")
            cur.execute("DELETE FROM orders WHERE table_label LIKE 'TEST %'")
            cur.execute("DELETE FROM tables WHERE label LIKE 'TEST %'")
            cur.execute("DELETE FROM dishes WHERE name_tg LIKE 'TEST %'")
            cur.execute(
                """
                DELETE FROM notifications
                WHERE staff_id IN (SELECT id FROM staff WHERE name LIKE 'TEST %')
                """
            )
            cur.execute("DELETE FROM staff WHERE name LIKE 'TEST %'")
            conn.commit()

            cur.execute(
                """
                INSERT INTO staff(name, role, salary_minor, language, active, created_at)
                VALUES ('TEST Пешхизмат', 'waiter', 0, 'tg', 1, '2026-12-26T12:00:00+05:00')
                RETURNING id
                """
            )
            waiter_id = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO staff(name, role, salary_minor, language, active, created_at)
                VALUES ('TEST Касир', 'cashier', 0, 'tg', 1, '2026-12-26T12:00:00+05:00')
                RETURNING id
                """
            )
            cashier_id = cur.fetchone()["id"]
            dish_ids = []
            for name, price in (("TEST Шӯрбо", 1500), ("TEST Чой", 500), ("TEST Ош", 2500)):
                cur.execute(
                    """
                    INSERT INTO dishes(name_tg, name_ru, name_en, price_minor, section_tg, section_ru, section_en, photo, photo_public_id, active)
                    VALUES (%s, %s, %s, %s, 'TEST Меню', 'TEST Меню', 'TEST Menu', '', '', 1)
                    RETURNING id
                    """,
                    (name, name, name, price),
                )
                dish_ids.append(cur.fetchone()["id"])
            cur.execute("INSERT INTO tables(label, status) VALUES ('TEST Стол 1', 'free') RETURNING id")
            table1 = cur.fetchone()["id"]
            cur.execute("INSERT INTO tables(label, status) VALUES ('TEST Стол 2', 'free') RETURNING id")
            table2 = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO orders(table_id, table_label, waiter_id, waiter_name, status, note, created_at)
                VALUES (%s, 'TEST Стол 1', %s, 'TEST Пешхизмат', 'new', 'TEST order', '2026-12-26T12:00:00+05:00')
                RETURNING id
                """,
                (table1, waiter_id),
            )
            order_id = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO order_items(order_id, dish_id, name_tg, name_ru, name_en, qty, price_minor)
                VALUES (%s, %s, 'TEST Шӯрбо', 'TEST Шӯрбо', 'TEST Шӯрбо', 1, 1500)
                RETURNING id
                """,
                (order_id, dish_ids[0]),
            )
            item_id = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO receipts(table_id, table_label, waiter_id, waiter_name, cashier_id, cashier_name, total_minor, language, paid, created_at, released)
                VALUES (%s, 'TEST Стол 1', %s, 'TEST Пешхизмат', %s, 'TEST Касир', 1500, 'tg', 0, '2026-12-26T12:00:00+05:00', 1)
                RETURNING id
                """,
                (table1, waiter_id, cashier_id),
            )
            receipt_id = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO expenses(kind, title, amount_minor, staff_id, staff_name, created_at)
                VALUES ('expense', 'TEST расход', 100, %s, 'TEST Касир', '2026-12-26T12:00:00+05:00')
                RETURNING id
                """,
                (cashier_id,),
            )
            expense_id = cur.fetchone()["id"]
            conn.commit()
            print("insert", "PASS", "ids", waiter_id, cashier_id, dish_ids, table1, table2, order_id, item_id, receipt_id, expense_id)

            cur.execute("SELECT name_tg FROM dishes WHERE id=%s", (dish_ids[0],))
            dish_name = cur.fetchone()["name_tg"]
            if dish_name != "TEST Шӯрбо":
                raise SystemExit(("select encoding", dish_name))
            print("select", "PASS")

            cur.execute("UPDATE dishes SET price_minor=1600 WHERE id=%s RETURNING price_minor", (dish_ids[0],))
            if cur.fetchone()["price_minor"] != 1600:
                raise SystemExit("update failed")
            conn.commit()
            print("update", "PASS")

            cur.execute("UPDATE tables SET status='busy' WHERE id=%s", (table1,))
            conn.rollback()
            cur.execute("SELECT status FROM tables WHERE id=%s", (table1,))
            if cur.fetchone()["status"] != "free":
                raise SystemExit("rollback failed")
            print("rollback", "PASS")

            try:
                cur.execute(
                    """
                    INSERT INTO orders(table_id, table_label, waiter_id, waiter_name, status, note, created_at)
                    VALUES (999999, 'TEST missing', %s, 'TEST Пешхизмат', 'new', '', '2026-12-26T12:00:00+05:00')
                    """,
                    (waiter_id,),
                )
                conn.commit()
                raise SystemExit("fk should fail")
            except Exception:
                conn.rollback()
                print("foreign_key", "PASS")

            try:
                cur.execute(
                    """
                    INSERT INTO dishes(name_tg, price_minor, section_tg)
                    VALUES ('TEST bad', -1, 'TEST Меню')
                    """
                )
                conn.commit()
                raise SystemExit("check should fail")
            except Exception:
                conn.rollback()
                print("invalid_data", "PASS")

            cur.execute("SELECT COUNT(*) AS c FROM dishes WHERE name_tg LIKE 'TEST %'")
            print("test_dishes", cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM staff WHERE name LIKE 'TEST %'")
            print("test_staff", cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM tables WHERE label LIKE 'TEST %'")
            print("test_tables", cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM orders WHERE table_label LIKE 'TEST %'")
            print("test_orders", cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM receipts WHERE table_label LIKE 'TEST %'")
            print("test_receipts", cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM expenses WHERE title LIKE 'TEST %'")
            print("test_expenses", cur.fetchone()["c"])
            cur.execute("SELECT COALESCE(MAX(id), 0) AS m FROM orders")
            max_order = cur.fetchone()["m"]
            cur.execute("SELECT COALESCE(MAX(id), 0) AS m FROM receipts")
            max_receipt = cur.fetchone()["m"]
            cur.execute("UPDATE counters SET value=%s WHERE name='order' AND value < %s", (max_order, max_order))
            cur.execute("UPDATE counters SET value=%s WHERE name='receipt' AND value < %s", (max_receipt, max_receipt))
            conn.commit()
            print("counters_synced", "PASS")
    finally:
        conn.close()
    print("OK")


if __name__ == "__main__":
    main()
