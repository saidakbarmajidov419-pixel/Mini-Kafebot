# Кафе Саидакбар — Telegram Mini App

Программа для сотрудников кафе. Пешхизмат принимает заказ, ошпаз отмечает готовность, касир видит только итог и подтверждает оплату. Админ ведёт меню, столы, сотрудников и зарплату.

Языки: таджикский, русский, английский.

## Технологии

- Frontend: HTML, CSS, JavaScript в `public/`
- Backend: Python `server.py`
- Локальная база: SQLite
- Публикация: Vercel, Railway, Neon PostgreSQL, Neon Object Storage

## Локальный запуск

```bash
py -3 server.py
```

Сайт: http://127.0.0.1:3000

Скопируйте `.env.example` в `.env` и задайте свой пароль админа. Первый локальный запуск без `.env` создаёт файл сам.

Локальный запуск использует `data/cafe.db`, даже если `neon env pull` уже записал `DATABASE_URL` в `.env`. Neon открывается только при `APP_ENV=production` или `CAFE_USE_NEON=1`. Пока `MEDIA_STORAGE=local`, фото блюд пишутся в `public/img/dishes/`.

## Переменные

Образцы:

- `.env.example` — backend
- `frontend.env.example` — адрес API для Vercel

Подробная таблица: `docs/ENVIRONMENT.md`.
Хранилище фото: `docs/STORAGE.md`.

## Схема Neon

Сначала только проверка:

```bash
py -3 scripts/migrate.py --check
```

Применение миграций и перенос данных запускаются отдельно и только после подтверждения.

## Проверки

```bash
py -3 tests/flow.py
py -3 tests/deploy.py
py -3 tests/storage.py
py -3 scripts/check_neon.py
py -3 scripts/check_storage.py
```

## Публикация

Кратко:

1. Проверить `.gitignore` и подготовить commit. Push только после подтверждения.
2. Использовать существующий проект Neon `ancient-cloud-29973554` и взять `DATABASE_URL`.
3. Использовать существующий private bucket `uploads`.
4. Сначала проверить схему на тестовой ветке Neon.
5. Запустить backend на Railway.
6. Опубликовать `public/` на Vercel с `API_URL`.

Полные шаги: `docs/DEPLOYMENT.md`.

Другие документы:

- `docs/ARCHITECTURE.md`
- `docs/ENVIRONMENT.md`
- `docs/STORAGE.md`
- `docs/TESTING.md`
