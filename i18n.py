"""Cafe clock (UTC+5) and Tajik / Russian / English text."""

from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=5))
LANGS = ("tg", "ru", "en")

# Each key is (Tajik, Russian, English).
STRINGS = {
    "role_admin": ("Админ", "Админ", "Admin"),
    "role_waiter": ("Пешхизмат", "Официант", "Waiter"),
    "role_cook": ("Ошпаз", "Повар", "Cook"),
    "role_cashier": ("Касир", "Кассир", "Cashier"),
    "role_staff": ("Корманд", "Сотрудник", "Staff"),
    "status_new": ("Нав", "Новый", "New"),
    "status_kitchen": ("Дар ошхона", "На кухне", "In the kitchen"),
    "status_ready": ("Омода", "Готово", "Ready"),
    "status_served": ("Дода шуд", "Отдано", "Served"),
    "status_bill": ("Ба ҳисоб", "К расчёту", "Bill"),
    "status_closed": ("Пӯшида", "Закрыт", "Closed"),
    "status_cancelled": ("Бекор", "Отменён", "Cancelled"),
    "table_free": ("Холӣ", "Свободен", "Free"),
    "table_busy": ("Банд", "Занят", "Busy"),
    "table_bill": ("Ба ҳисоб", "К расчёту", "Bill"),
    "table": ("Стол", "Стол", "Table"),
    "somoni_word": ("сомонӣ", "сомони", "somoni"),
    "note_word": ("Эзоҳ", "Примечание", "Note"),
    "login_button": ("Даромадан", "Войти", "Log in"),
    "login_name": ("Ном", "Имя", "Login"),
    "login_password": ("Парол", "Пароль", "Password"),
    "pick_name": ("Номи худро интихоб кунед", "Выберите своё имя", "Choose your name"),
    "no_staff_login": (
        "Ҳоло корманди фаъол нест. Админ аввал кормандро илова мекунад.",
        "Нет активных сотрудников. Сначала админ добавляет сотрудника.",
        "There are no active staff yet. An admin adds them first.",
    ),
    "back": ("Бозгашт", "Назад", "Back"),
    "logout": ("Баромадан", "Выйти", "Log out"),
    "save": ("Нигоҳ доштан", "Сохранить", "Save"),
    "add": ("Илова кардан", "Добавить", "Add"),
    "edit": ("Тағйир", "Изменить", "Edit"),
    "cancel": ("Бекор", "Отмена", "Cancel"),
    "yes": ("Ҳа", "Да", "Yes"),
    "delete": ("Нест кардан", "Удалить", "Delete"),
    "active": ("Фаъол", "Активен", "Active"),
    "inactive": ("Хомӯш", "Отключён", "Inactive"),
    "search": ("Ҷустуҷӯ", "Поиск", "Search"),
    "search_ph": (
        "Пешхизмат, стол ё рақами заказ",
        "Официант, стол или номер заказа",
        "Waiter, table, or order number",
    ),
    "date": ("Сана", "Дата", "Date"),
    "today": ("Имрӯз", "Сегодня", "Today"),
    "all": ("Ҳама", "Все", "All"),
    "filter_role": ("Нақш", "Роль", "Role"),
    "filter_waiter": ("Пешхизмат", "Официант", "Waiter"),
    "filter_table": ("Стол", "Стол", "Table"),
    "filter_table_ph": ("Рақами стол", "Номер стола", "Table"),
    "no_messages": ("Паём нест", "Сообщений нет", "No messages"),
    "no_orders": ("Закази кушода нест", "Открытых заказов нет", "No open orders"),
    "no_tables": ("Стол нест", "Столов нет", "No tables"),
    "no_dishes": ("Таом нест", "Блюд нет", "No dishes"),
    "no_bills": ("Столи ба ҳисоб нест", "Нет столов к расчёту", "No tables waiting for the bill"),
    "no_payments": ("Пардохт нест", "Выплат нет", "No payments"),
    "no_receipts": ("Чек нест", "Чеков нет", "No receipts"),
    "no_notifications": ("Огоҳӣ нест", "Уведомлений нет", "No alerts"),
    "no_results": ("Чизе ёфт нашуд", "Ничего не найдено", "Nothing found"),
    "qty": ("Миқдор", "Количество", "Qty"),
    "note": ("Эзоҳ ба ошпаз", "Примечание повару", "Note for the cook"),
    "note_ph": ("Масалан: бе пиёз", "Например: без лука", "For example: no onion"),
    "note_kept": (
        "Эзоҳ тарҷума намешавад.",
        "Примечание не переводится.",
        "The note is not translated.",
    ),
    "submit_order": ("Заказро сабт кардан", "Записать заказ", "Save order"),
    "total": ("Ҷамъ", "Итого", "Total"),
    "from": ("Аз кӣ", "От кого", "From"),
    "to": ("Ба кӣ", "Кому", "To"),
    "order": ("Заказ", "Заказ", "Order"),
    "time": ("Вақт", "Время", "Time"),
    "price": ("Нарх", "Цена", "Price"),
    "section": ("Бахш", "Раздел", "Section"),
    "name": ("Ном", "Имя", "Name"),
    "role": ("Нақш", "Роль", "Role"),
    "salary": ("Маош", "Зарплата", "Salary"),
    "status": ("Ҳолат", "Статус", "Status"),
    "name_tg": ("Номи тоҷикӣ", "Название на таджикском", "Tajik name"),
    "name_ru": ("Номи русӣ", "Название на русском", "Russian name"),
    "name_en": ("Номи англисӣ", "Название на английском", "English name"),
    "section_tg": ("Бахш ба тоҷикӣ", "Раздел на таджикском", "Section in Tajik"),
    "section_ru": ("Бахш ба русӣ", "Раздел на русском", "Section in Russian"),
    "section_en": ("Бахш ба англисӣ", "Раздел на английском", "Section in English"),
    "required_tg": (
        "Тоҷикӣ ҳатмӣ аст. Агар русӣ ё англисӣ холӣ бошад, номи тоҷикӣ меояд.",
        "Таджикское название обязательно. Если русское или английское пустое, показывается таджикское.",
        "The Tajik name is required. An empty Russian or English name falls back to Tajik.",
    ),
    "monthly_salary": ("Маош барои як моҳ", "Зарплата за месяц", "Monthly salary"),
    "pay_amount": ("Маблағ", "Сумма", "Amount"),
    "pay_date": ("Санаи додани маош", "Дата выплаты", "Pay date"),
    "pay_note": ("Эзоҳ", "Примечание", "Note"),
    "pay_note_ph": ("Ихтиёрӣ", "Необязательно", "Optional"),
    "record_pay": ("Сабти маош", "Записать выплату", "Record payment"),
    "payments": ("Пардохтҳо", "Выплаты", "Payments"),
    "recorded_by": ("Кӣ сабт кард", "Кто записал", "Recorded by"),
    "orders_count": ("Шумораи заказ", "Число заказов", "Orders"),
    "tables_count": ("Шумораи стол", "Число столов", "Tables"),
    "orders_sum": ("Маблағи заказҳо", "Сумма заказов", "Order total"),
    "items": ("Таркиб", "Состав", "Items"),
    "change_password": ("Иваз кардани парол", "Сменить пароль", "Change password"),
    "old_password": ("Пароли кӯҳна", "Старый пароль", "Current password"),
    "new_password": ("Пароли нав", "Новый пароль", "New password"),
    "add_admin": ("Админи нав", "Новый админ", "New admin"),
    "admins": ("Админҳо", "Админы", "Admins"),
    "password_changed": ("Парол иваз шуд", "Пароль изменён", "Password changed"),
    "saved": ("Сабт шуд", "Сохранено", "Saved"),
    "table_label": ("Рақам ё номи стол", "Номер или имя стола", "Table number or name"),
    "table_label_ph": ("5 ё Кабина", "5 или Кабина", "5 or Cabin"),
    "create_table": ("Иловаи стол", "Добавить стол", "Add table"),
    "new_staff": ("Корманди нав", "Новый сотрудник", "New staff"),
    "edit_staff": ("Тағйири корманд", "Изменить сотрудника", "Edit staff"),
    "new_dish": ("Таоми нав", "Новое блюдо", "New dish"),
    "edit_dish": ("Тағйири таом", "Изменить блюдо", "Edit dish"),
    "edit_payment": ("Ислоҳи пардохт", "Исправить выплату", "Edit payment"),
    "reset_form": ("Формаро тоза кардан", "Очистить форму", "Clear form"),
    "mark_read": ("Ҳамаро хондам", "Прочитать все", "Mark all read"),
    "overview_open": ("Кушода", "Открыт", "Open"),
    "overview_paid": ("Пул гирифта шуд", "Оплачено", "Paid"),
    "overview_bill": ("Ба ҳисоб", "К расчёту", "Bill"),
    "overview_cancel": ("Бекор", "Отменён", "Cancelled"),
    "to_guest": ("Ба мизоҷ нишон додан", "Показать гостю", "Show to guest"),
    "exit_guest": ("Бозгашт", "Назад", "Back"),
    "notifications": ("Огоҳӣ", "Уведомления", "Alerts"),
    "messages": ("Паёмҳо", "Сообщения", "Messages"),
    "employees": ("Кормандон", "Сотрудники", "Staff"),
    "payroll": ("Маош", "Зарплата", "Salary"),
    "oversight": ("Назорат", "Контроль", "Oversight"),
    "food_menu": ("Менюи таом", "Меню блюд", "Food menu"),
    "tables": ("Столҳо", "Столы", "Tables"),
    "cafe_name": ("Номи кафе", "Название кафе", "Cafe name"),
    "receipts": ("Чекҳо", "Чеки", "Receipts"),
    "password": ("Парол", "Пароль", "Password"),
    "access": ("Даромад", "Доступ", "Access"),
    "take_table": (
        "Ман ин столро хизмат мекунам",
        "Я обслуживаю этот стол",
        "I am serving this table",
    ),
    "served_btn": ("Гирифтам / ба миз додам", "Забрал / отнёс на стол", "Picked up / served"),
    "send_bill": ("Столро ба ҳисоб фирист", "Отправить стол к расчёту", "Send table to the bill"),
    "cook_take": ("Гирифтам", "Взял", "Taken"),
    "cook_ready": ("Омода шуд", "Готово", "Ready"),
    "paid_btn": ("Пул гирифта шуд", "Оплачено", "Paid"),
    "receipt": ("Чек", "Чек", "Receipt"),
    "new_order": ("Закази нав", "Новый заказ", "New order"),
    "table_number": ("Рақами стол", "Номер стола", "Table number"),
    "send_check": ("Чекро ба кассир фирист", "Отправить чек кассиру", "Send the check to the cashier"),
    "send_cook": ("Ба ошпаз фирист", "Отправить повару", "Send to the cook"),
    "order_to_cook": (
        "Заказ ба ошпаз фиристода шуд",
        "Заказ отправлен повару",
        "Order sent to the cook",
    ),
    "my_checks": ("Чекҳои ман", "Мои чеки", "My checks"),
    "accept_order": ("Қабул кардан", "Принять", "Accept"),
    "order_accepted": ("Заказ қабул шуд", "Заказ принят", "Order accepted"),
    "check_to_cashier": (
        "Чек ба кассир фиристода шуд",
        "Чек отправлен кассиру",
        "Check sent to the cashier",
    ),
    "cancel_order": ("Бекор кардани заказ", "Отменить заказ", "Cancel order"),
    "my_tables": ("Столҳои ман", "Мои столы", "My tables"),
    "free_tables": ("Столҳои холӣ", "Свободные столы", "Free tables"),
    "open_orders": ("Заказҳои кушода", "Открытые заказы", "Open orders"),
    "send_bill_q": ("Столро ба ҳисоб фиристем?", "Отправить стол к расчёту?", "Send this table to the bill?"),
    "cancel_q": ("Ин заказ бекор шавад?", "Отменить этот заказ?", "Cancel this order?"),
    "pay_q": ("Пул гирифта шуд?", "Деньги получены?", "Mark as paid?"),
    "delete_q": ("Ин стол нест шавад?", "Удалить этот стол?", "Delete this table?"),
    "staff_no_password": (
        "Корманд логин ва парол надорад. Ӯ номи худро аз рӯйхат интихоб мекунад.",
        "У сотрудника нет логина и пароля. Он выбирает своё имя из списка.",
        "Staff have no login or password. They pick their name from the list.",
    ),
    "msg_readonly": (
        "Паёмҳо танҳо барои хондан ҳастанд.",
        "Сообщения только для чтения.",
        "Messages are read-only.",
    ),
    "cashier_only_total": (
        "Ба мизоҷ фақат маблағи умумӣ гуфта мешавад. Нархнома ва майдони нарх нест.",
        "Гостю называется только итоговая сумма. Цены вручную не вводятся.",
        "Tell the guest the total only. There is no price list and no price field.",
    ),
    "cannot_edit_total": (
        "Сумма худаш ҳисоб мешавад. Касир онро иваз карда наметавонад.",
        "Сумма считается сама. Кассир не может её изменить.",
        "The total is calculated. The cashier cannot change it.",
    ),
    "switch_before_guest": (
        "Пеш аз нишон додан ба мизоҷ забонро иваз карда метавонед. Сумма ҳамон мемонад.",
        "Перед показом гостю можно сменить язык. Сумма не изменится.",
        "You can switch the language before showing the guest. The total stays the same.",
    ),
    "tg_hint": (
        "Агар Telegram пайваст набошад, паём дар ҳамин ҷо мемонад.",
        "Если Telegram не подключён, сообщение остаётся здесь.",
        "If Telegram is not linked, the message stays here.",
    ),
    "tg_linked": ("Telegram пайваст аст", "Telegram подключён", "Telegram linked"),
    "tg_not": ("Telegram пайваст нест", "Telegram не подключён", "Telegram not linked"),
    "no_cook": (
        "Ошпази фаъол нест. Заказ сабт шуд ва дар панели админ мемонад.",
        "Нет активного повара. Заказ записан и виден админу.",
        "No active cook. The order is saved and stays on the admin feed.",
    ),
    "no_cashier": (
        "Кассири фаъол нест. Стол ба ҳисоб рафт ва дар панели админ мемонад.",
        "Нет активного кассира. Стол отправлен к расчёту и виден админу.",
        "No active cashier. The table was sent to the bill and stays on the admin feed.",
    ),
    "salary_hint": (
        "Маблағ барои як моҳ. Додани маош дар поён сабт мешавад.",
        "Сумма за месяц. Выплату записываете ниже.",
        "Monthly amount. Record a payout below.",
    ),
    "menu_hint": (
        "Нархи таом ба забон вобаста нест. Номи тоҷикӣ ҳатмӣ аст.",
        "Цена не зависит от языка. Таджикское название обязательно.",
        "The price does not depend on language. The Tajik name is required.",
    ),
    "dish_photo": ("Сурати таом", "Фото блюда", "Dish photo"),
    "photo_hint": (
        "Барои ҳар таом сурати худи ҳамон таомро интихоб кунед. Бе сурат, сурати таоми дигар нишон дода намешавад.",
        "Для каждого блюда выберите его собственное фото. Без фото чужое блюдо не показывается.",
        "Choose this dish's own photo. Without one, another dish's photo is not shown.",
    ),
    "tables_hint": (
        "Агар танҳо рақам нависед (5), дар экран «Стол» ва рақам меояд. Барои кабина ном нависед.",
        "Если написать только номер (5), на экране будет слово «Стол» и номер. Для кабины напишите имя.",
        "A number such as 5 is shown with the word Table. A name such as Cabin stays as written.",
    ),
    "cafe_hint": (
        "Ин ном дар сарлавҳа ва дар чек, бо забони интихобшуда, меояд.",
        "Это имя в заголовке и на чеке, на выбранном языке.",
        "This name appears in the header and on the receipt, in the selected language.",
    ),
    "access_hint": (
        "Админ бо логин ва парол медарояд. Корманд танҳо бо ном.",
        "Админ входит логином и паролем. Сотрудник — только по имени.",
        "Admins sign in with a login and password. Staff sign in by name only.",
    ),
    "empty_kitchen": ("Закази нав нест", "Новых заказов нет", "No new orders"),
    "cook_hint": ("Нарх ва пул дар ин ҷо нест.", "Здесь нет цен и оплаты.", "Prices and payment are not here."),
    "receipts_hint": (
        "Ҷустуҷӯ аз рӯи рақами чек, стол ва сана.",
        "Поиск по номеру чека, столу и дате.",
        "Search by receipt number, table, and date.",
    ),
    "who_served": ("Кӣ хизмат кард", "Кто обслуживал", "Served by"),
    "language_shown": ("Забони чек", "Язык чека", "Receipt language"),
    "paid_yes": ("Пул гирифта шуд", "Оплачено", "Paid"),
    "paid_no": ("Ҳанӯз не", "Ещё нет", "Not yet"),
    "ready_now": ("Омода аст — баред", "Готово — можно забирать", "Ready to serve"),
    "at_cashier": ("Дар кассир", "У кассира", "With the cashier"),
    "working": ("Интизор шавед…", "Подождите…", "Please wait…"),
    "line_total": ("Ҷамъи ин заказ", "Сумма этого заказа", "This order"),
    "pay_done": ("Пул гирифта шуд", "Оплачено", "Paid"),
    "order_saved": ("Заказ сабт шуд", "Заказ записан", "Order saved"),
    "bill_sent": ("Ба ҳисоб фиристода шуд", "Отправлено к расчёту", "Sent to the bill"),
    "served_done": ("Ба миз дода шуд", "Отнесено на стол", "Served"),
    "cancelled_done": ("Заказ бекор шуд", "Заказ отменён", "Order cancelled"),
    "took_table": ("Стол гирифта шуд", "Стол ваш", "Table is yours"),
    "staff_saved": ("Корманд сабт шуд", "Сотрудник сохранён", "Staff saved"),
    "dish_saved": ("Таом сабт шуд", "Блюдо сохранено", "Dish saved"),
    "purchases": ("Харидҳо", "Покупки", "Purchases"),
    "product_name": ("Номи маҳсулот", "Название продукта", "Product name"),
    "purchase_saved": ("Харид сабт шуд", "Покупка записана", "Purchase saved"),
    "expenses": ("Хароҷот", "Расходы", "Expenses"),
    "expense_name": ("Номи хароҷот", "Название расхода", "Expense name"),
    "expense_total": ("Ҷамъи хароҷот", "Сумма расходов", "Expense total"),
    "expense_saved": ("Хароҷот сабт шуд", "Расход записан", "Expense saved"),
    "no_expenses": ("Хароҷот нест", "Расходов нет", "No expenses"),
    "bills": ("Ҳисобҳо", "Счета", "Bills"),
    "net_speed": ("{n} Мбит/с", "{n} Мбит/с", "{n} Mbps"),
    "net_offline": ("Бе интернет", "Нет сети", "Offline"),
    "table_saved": ("Стол сабт шуд", "Стол добавлен", "Table added"),
    "table_deleted": ("Стол нест шуд", "Стол удалён", "Table deleted"),
    "cafe_saved": ("Номи кафе сабт шуд", "Название сохранено", "Cafe name saved"),
    "pay_saved": ("Маош сабт шуд", "Выплата записана", "Payout recorded"),
    "admin_saved": ("Админ илова шуд", "Админ добавлен", "Admin added"),
    "oversight_waiters": ("Пешхизматҳо", "Официанты", "Waiters"),
    "oversight_tables": ("Столҳо", "Столы", "Tables"),
    "cook_name": ("Ошпаз", "Повар", "Cook"),
    "cashier": ("Касир", "Кассир", "Cashier"),
    "bot_start": (
        "Кафе. Барои кор барномаро кушоед ва номи худро интихоб кунед.",
        "Кафе. Откройте приложение и выберите своё имя.",
        "Cafe. Open the app and choose your name.",
    ),
    "bot_open": ("Кушодани барнома", "Открыть приложение", "Open the app"),
    "aud_cooks": ("Ҳамаи ошпазҳо", "Все повара", "All cooks"),
    "aud_cashiers": ("Ҳамаи кассирҳо", "Все кассиры", "All cashiers"),
    "aud_none": ("—", "—", "—"),
    "receipt_no": ("Чек №{id}", "Чек №{id}", "Receipt №{id}"),
    "order_no": ("Заказ №{id}", "Заказ №{id}", "Order №{id}"),
    "tpl_order_new": (
        "Закази нав №{id}. {table}. Пешхизмат: {waiter}.\n{items}.",
        "Новый заказ №{id}. {table}. Официант: {waiter}.\n{items}.",
        "New order №{id}. {table}. Waiter: {waiter}.\n{items}.",
    ),
    "tpl_order_new_note": (
        "Закази нав №{id}. {table}. Пешхизмат: {waiter}.\n{items}. Эзоҳ: {note}.",
        "Новый заказ №{id}. {table}. Официант: {waiter}.\n{items}. Примечание: {note}.",
        "New order №{id}. {table}. Waiter: {waiter}.\n{items}. Note: {note}.",
    ),
    "tpl_order_taken": (
        "Ошпаз {cook} закази №{id}-ро гирифт. {table}.",
        "Повар {cook} взял заказ №{id}. {table}.",
        "Cook {cook} took order №{id}. {table}.",
    ),
    "tpl_order_ready": (
        "Закази №{id} омода аст. {table}. Метавонед баред.",
        "Заказ №{id} готов. {table}. Можно забирать.",
        "Order №{id} is ready. {table}. You can pick it up.",
    ),
    "tpl_order_served": (
        "Пешхизмат {waiter} закази №{id}-ро ба миз дод. {table}.",
        "Официант {waiter} отнёс заказ №{id} на стол. {table}.",
        "Waiter {waiter} served order №{id}. {table}.",
    ),
    "tpl_bill": (
        "{table} ба ҳисоб. Пешхизмат: {waiter}. Ҷамъ: {total}.",
        "{table} к расчёту. Официант: {waiter}. Итого: {total}.",
        "{table}, bill. Waiter: {waiter}. Total: {total}.",
    ),
    "tpl_receipt": (
        "Чек №{id} бароварда шуд. {table}. Ҷамъ: {total}.",
        "Чек №{id} открыт. {table}. Итого: {total}.",
        "Receipt №{id} opened. {table}. Total: {total}.",
    ),
    "tpl_payment": (
        "Пул гирифта шуд. {table}. Чек №{id}. Ҷамъ: {total}. Касир: {cashier}.",
        "Оплачено. {table}. Чек №{id}. Итого: {total}. Кассир: {cashier}.",
        "Paid. {table}. Receipt №{id}. Total: {total}. Cashier: {cashier}.",
    ),
    "tpl_cancel": (
        "Закази №{id} бекор шуд. {table}. Пешхизмат: {waiter}.",
        "Заказ №{id} отменён. {table}. Официант: {waiter}.",
        "Order №{id} cancelled. {table}. Waiter: {waiter}.",
    ),
    "tpl_table_taken": (
        "{waiter} столро гирифт: {table}.",
        "{waiter} взял стол: {table}.",
        "{waiter} took a table: {table}.",
    ),
    "tpl_staff_added": (
        "Корманд илова шуд: {name}, {role}, маош {amount}.",
        "Сотрудник добавлен: {name}, {role}, зарплата {amount}.",
        "Staff added: {name}, {role}, salary {amount}.",
    ),
    "tpl_staff_off": (
        "Корманд хомӯш шуд: {name}.",
        "Сотрудник отключён: {name}.",
        "Staff deactivated: {name}.",
    ),
    "tpl_staff_on": (
        "Корманд фаъол шуд: {name}.",
        "Сотрудник включён: {name}.",
        "Staff activated: {name}.",
    ),
    "tpl_staff_updated": (
        "Корманд тағйир ёфт: {name}, {role}, маош {amount}.",
        "Сотрудник изменён: {name}, {role}, зарплата {amount}.",
        "Staff updated: {name}, {role}, salary {amount}.",
    ),
    "tpl_salary": (
        "Маош сабт шуд: {name}, {date}, {amount}{note}.",
        "Зарплата записана: {name}, {date}, {amount}{note}.",
        "Salary recorded: {name}, {date}, {amount}{note}.",
    ),
    "tpl_salary_edit": (
        "Маош ислоҳ шуд: {name}, {date}, {amount}{note}. Пештар: {before}.",
        "Выплата исправлена: {name}, {date}, {amount}{note}. Было: {before}.",
        "Payout corrected: {name}, {date}, {amount}{note}. Before: {before}.",
    ),
    "tpl_admin_added": (
        "Админ илова шуд: {name}.",
        "Админ добавлен: {name}.",
        "Admin added: {name}.",
    ),
    "error_generic": (
        "Хатогӣ рӯй дод. Боз як бор кӯшиш кунед.",
        "Произошла ошибка. Попробуйте ещё раз.",
        "Something went wrong. Try again.",
    ),
    "error_bad_login": (
        "Ном ё парол нодуруст аст.",
        "Имя или пароль неверные.",
        "The login or password is wrong.",
    ),
    "error_session": (
        "Даромад қатъ шуд. Боз дароед.",
        "Вход прерван. Войдите снова.",
        "Your session ended. Sign in again.",
    ),
    "error_forbidden": (
        "Ин бахш барои шумо нест.",
        "Этот раздел вам недоступен.",
        "This section is not for you.",
    ),
    "error_not_found": ("Ёфт нашуд.", "Не найдено.", "Not found."),
    "error_duplicate_name": (
        "Чунин ном аллакай ҳаст.",
        "Такое имя уже есть.",
        "That name is already used.",
    ),
    "error_name_required": ("Номро нависед.", "Напишите имя.", "Enter a name."),
    "error_name_long": ("Ном дароз аст.", "Имя слишком длинное.", "The name is too long."),
    "error_role_invalid": ("Нақшро интихоб кунед.", "Выберите роль.", "Choose a role."),
    "error_table_taken": (
        "Ин столро каси дигар хизмат мекунад.",
        "Этот стол обслуживает другой официант.",
        "Another waiter is serving this table.",
    ),
    "error_not_your_table": ("Ин столи шумо нест.", "Это не ваш стол.", "This is not your table."),
    "error_need_items": (
        "Ҳадди ақал як таом лозим аст.",
        "Нужно хотя бы одно блюдо.",
        "Add at least one dish.",
    ),
    "error_need_table": ("Аввал столро интихоб кунед.", "Сначала выберите стол.", "Choose a table first."),
    "error_bad_qty": ("Миқдор нодуруст аст.", "Количество неверное.", "The quantity is invalid."),
    "error_cannot_cancel": (
        "Ин заказро бекор кардан мумкин нест.",
        "Этот заказ нельзя отменить.",
        "This order cannot be cancelled.",
    ),
    "error_bad_status": ("Ин амал ҳоло мумкин нест.", "Это действие сейчас нельзя.", "That action is not available now."),
    "error_already_paid": (
        "Пул аллакай гирифта шудааст.",
        "Оплата уже отмечена.",
        "This bill is already paid.",
    ),
    "error_not_billing": ("Ин стол ба ҳисоб нест.", "Этот стол не на расчёте.", "This table is not on the bill."),
    "error_empty_bill": (
        "Дар стол закази кушода нест.",
        "На столе нет открытого заказа.",
        "This table has no open order.",
    ),
    "error_tg_name_required": (
        "Номи тоҷикӣ ҳатмӣ аст.",
        "Таджикское название обязательно.",
        "The Tajik name is required.",
    ),
    "error_section_required": (
        "Бахши тоҷикӣ ҳатмӣ аст.",
        "Раздел на таджикском обязателен.",
        "The Tajik section is required.",
    ),
    "error_price_invalid": ("Нарх нодуруст аст.", "Цена неверная.", "The price is invalid."),
    "error_photo_invalid": ("Сурат нодуруст аст.", "Фото не подходит.", "That photo cannot be used."),
    "error_photo_big": ("Сурат хеле калон аст.", "Фото слишком большое.", "That photo is too large."),
    "error_photo_store": (
        "Сурат захира нашуд. Бори дигар кӯшиш кунед.",
        "Фото не сохранилось. Попробуйте ещё раз.",
        "The photo was not saved. Try again.",
    ),
    "error_rate_limited": (
        "Кӯшишҳо зиёданд. Каме интизор шавед.",
        "Слишком много попыток. Подождите немного.",
        "Too many attempts. Wait a moment.",
    ),
    "error_unavailable": (
        "Барнома ҳозир дастрас нест.",
        "Программа сейчас недоступна.",
        "The app is unavailable right now.",
    ),
    "error_amount_invalid": ("Маблағ нодуруст аст.", "Сумма неверная.", "The amount is invalid."),
    "error_bad_date": ("Сана нодуруст аст.", "Дата неверная.", "The date is invalid."),
    "error_cannot_delete": (
        "Ин столро нест кардан мумкин нест. Дар он заказ ҳаст.",
        "Этот стол нельзя удалить. По нему есть заказы.",
        "This table cannot be deleted. It has orders.",
    ),
    "error_table_in_use": ("Стол ҳоло банд аст.", "Стол сейчас занят.", "The table is in use."),
    "error_table_at_bill": (
        "Стол аллакай ба ҳисоб рафтааст.",
        "Стол уже отправлен к расчёту.",
        "This table is already on the bill.",
    ),
    "error_duplicate_table": ("Чунин стол ҳаст.", "Такой стол уже есть.", "That table already exists."),
    "error_label_required": (
        "Рақам ё номи столро нависед.",
        "Напишите номер или имя стола.",
        "Enter a table number or name.",
    ),
    "error_password_short": (
        "Парол аз 4 то 200 ҳарф бошад.",
        "Пароль должен быть от 4 до 200 символов.",
        "Use a password of 4 to 200 characters.",
    ),
    "error_password_wrong": (
        "Пароли кӯҳна нодуруст аст.",
        "Старый пароль неверный.",
        "The current password is wrong.",
    ),
    "error_password_required": ("Паролро нависед.", "Напишите пароль.", "Enter a password."),
    "error_bad_language": ("Забон нодуруст аст.", "Язык неверный.", "The language is invalid."),
    "error_note_long": ("Эзоҳ дароз аст.", "Примечание слишком длинное.", "The note is too long."),
    "error_no_such_dish": ("Таом ёфт нашуд.", "Блюдо не найдено.", "Dish not found."),
    "error_dish_inactive": (
        "Ин таом ҳоло дар меню нест.",
        "Этого блюда сейчас нет в меню.",
        "This dish is not on the menu.",
    ),
    "error_too_many_items": ("Дар заказ таом бисёр аст.", "В заказе слишком много блюд.", "Too many dishes in the order."),
    "error_bad_json": ("Маълумот нодуруст аст.", "Данные неверные.", "The data is invalid."),
    "error_duplicate_login": ("Чунин логин ҳаст.", "Такой логин уже есть.", "That login is already used."),
    "error_login_required": ("Логинро нависед.", "Напишите логин.", "Enter a login."),
    "error_login_short": (
        "Логин аз 3 то 40 ҳарф бошад.",
        "Логин должен быть от 3 до 40 символов.",
        "Use a login of 3 to 40 characters.",
    ),
}


def _build():
    out = {lang: {} for lang in LANGS}
    for key, values in STRINGS.items():
        if len(values) != 3:
            raise RuntimeError(key)
        for lang, value in zip(LANGS, values):
            out[lang][key] = value
    return out


TEXT = _build()


def norm_lang(lang):
    return lang if lang in TEXT else "tg"


def t(lang, key, **kwargs):
    lang = norm_lang(lang)
    text = TEXT[lang].get(key) or TEXT["tg"].get(key) or key
    for name, value in kwargs.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def bundle(lang):
    return TEXT[norm_lang(lang)]


def now():
    return datetime.now(TZ)


def now_iso():
    return now().isoformat(timespec="seconds")


def today_str():
    return now().date().isoformat()


def fmt_dt(value):
    if not value:
        return ""
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=TZ)
    else:
        moment = moment.astimezone(TZ)
    return moment.strftime("%d.%m.%Y, %H:%M")


def fmt_day(value):
    try:
        year, month, day = str(value).split("-")
        return f"{int(day):02d}.{int(month):02d}.{year}"
    except (TypeError, ValueError):
        return str(value or "")


def format_amount(minor):
    minor = int(minor or 0)
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    whole, frac = divmod(minor, 100)
    if frac == 0:
        return f"{sign}{whole}"
    if frac % 10 == 0:
        return f"{sign}{whole}.{frac // 10}"
    return f"{sign}{whole}.{frac:02d}"


def money(minor, lang):
    return f"{format_amount(minor)} {t(lang, 'somoni_word')}"


def format_table(label, lang):
    label = (label or "").strip()
    if not label:
        return t(lang, "table")
    low = label.casefold()
    if low.startswith("стол") or low.startswith("table") or low.startswith("миз"):
        return label
    if label.isdigit():
        return f"{t(lang, 'table')} {label}"
    return label


def pick_name(row, lang, prefix="name"):
    if not row:
        return ""
    current = (row.get(f"{prefix}_{norm_lang(lang)}") or "").strip()
    if current:
        return current
    return (row.get(f"{prefix}_tg") or "").strip()


def items_line(items, lang):
    parts = []
    for item in items or []:
        parts.append(f"{item['qty']} × {pick_name(item, lang)}")
    return ", ".join(parts)


def role_label(role, lang):
    return t(lang, f"role_{role}") if role else ""


def status_label(status, lang):
    return t(lang, f"status_{status}") if status else ""


def audience_text(payload, lang):
    audience = (payload or {}).get("audience")
    if audience == "cooks":
        return t(lang, "aud_cooks")
    if audience == "cashiers":
        return t(lang, "aud_cashiers")
    if audience == "waiter":
        return payload.get("audience_name") or t(lang, "role_waiter")
    if audience == "admin":
        return t(lang, "role_admin")
    return t(lang, "aud_none")


def render_event(payload, lang):
    payload = payload or {}
    lang = norm_lang(lang)
    kind = payload.get("type")
    table = format_table(payload.get("table_label") or "", lang)
    total = money(payload.get("total_minor") or 0, lang)
    items = items_line(payload.get("items") or [], lang)
    note = (payload.get("note") or "").strip()
    fields = {
        "id": payload.get("order_id") or payload.get("receipt_id") or "",
        "table": table,
        "waiter": payload.get("waiter_name") or "",
        "cook": payload.get("cook_name") or "",
        "cashier": payload.get("cashier_name") or "",
        "items": items,
        "note": note,
        "total": total,
        "name": payload.get("staff_name") or payload.get("actor_name") or "",
        "role": role_label(payload.get("staff_role") or "", lang),
        "amount": money(payload.get("amount_minor") or payload.get("salary_minor") or 0, lang),
        "date": fmt_day(payload.get("pay_date") or ""),
        "before": money(payload.get("prev_minor") or 0, lang),
        "note_text": note,
    }
    pay_note = (payload.get("pay_note") or "").strip()
    fields["note"] = f" ({pay_note})" if pay_note and kind in ("salary_recorded", "salary_edited") else note

    if kind == "order_new":
        key = "tpl_order_new_note" if note else "tpl_order_new"
        return t(lang, key, **fields)
    if kind == "order_taken":
        return t(lang, "tpl_order_taken", **fields)
    if kind == "order_ready":
        return t(lang, "tpl_order_ready", **fields)
    if kind == "order_served":
        return t(lang, "tpl_order_served", **fields)
    if kind == "table_bill":
        return t(lang, "tpl_bill", **fields)
    if kind == "receipt_shown":
        fields["id"] = payload.get("receipt_id") or ""
        return t(lang, "tpl_receipt", **fields)
    if kind == "payment":
        fields["id"] = payload.get("receipt_id") or ""
        return t(lang, "tpl_payment", **fields)
    if kind == "order_cancelled":
        return t(lang, "tpl_cancel", **fields)
    if kind == "table_taken":
        return t(lang, "tpl_table_taken", **fields)
    if kind == "staff_added":
        fields["amount"] = money(payload.get("salary_minor") or 0, lang)
        return t(lang, "tpl_staff_added", **fields)
    if kind == "staff_disabled":
        return t(lang, "tpl_staff_off", **fields)
    if kind == "staff_enabled":
        return t(lang, "tpl_staff_on", **fields)
    if kind == "staff_updated":
        fields["amount"] = money(payload.get("salary_minor") or 0, lang)
        return t(lang, "tpl_staff_updated", **fields)
    if kind == "salary_recorded":
        fields["note"] = f" ({pay_note})" if pay_note else ""
        return t(lang, "tpl_salary", **fields)
    if kind == "salary_edited":
        fields["note"] = f" ({pay_note})" if pay_note else ""
        return t(lang, "tpl_salary_edit", **fields)
    if kind == "admin_added":
        return t(lang, "tpl_admin_added", name=payload.get("staff_name") or payload.get("actor_name") or "")
    return kind or ""
