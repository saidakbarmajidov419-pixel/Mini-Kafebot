# Кафе Саидакбар — Telegram Mini App

Программа для сотрудников кафе. Пешхизмат принимает заказ, ошпаз отмечает готовность, касир видит только итог и подтверждает оплату. Админ ведёт меню, столы, сотрудников и зарплату.

Языки: таджикский, русский, английский.

## Технологии

- Frontend: HTML, CSS, JavaScript в `public/`
- Backend: Python `server.py`
- Локальная база: SQLite
- Публикация: Vercel, Railway, Neon PostgreSQL, Cloudinary

## Локальный запуск

```bash
py -3 server.py
```

Сайт: http://127.0.0.1:3000

Скопируйте `.env.example` в `.env` и задайте свой пароль админа. Первый локальный запуск без `.env` создаёт файл сам.

Пока `DATABASE_URL` пустой, используется `data/cafe.db`. Пока `MEDIA_STORAGE=local`, фото блюд пишутся в `public/img/dishes/`.

## Переменные

Образцы:

- `.env.example` — backend
- `frontend.env.example` — адрес API для Vercel

Подробная таблица: `docs/ENVIRONMENT.md`.

## Проверки

```bash
py -3 tests/flow.py
py -3 tests/deploy.py
```

## Публикация

Кратко:

1. Отправить код в GitHub.
2. Создать базу Neon и взять `DATABASE_URL`.
3. Запустить backend на Railway.
4. Подключить Cloudinary.
5. Опубликовать `public/` на Vercel с `API_URL`.

Полные шаги: `docs/DEPLOYMENT.md`.

Другие документы:

- `docs/ARCHITECTURE.md`
- `docs/ENVIRONMENT.md`
- `docs/TESTING.md`
